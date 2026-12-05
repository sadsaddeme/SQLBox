"""教练 agent：状态机 + 工具调用 + 分级提示。

对应 docs/09_Agent构建指南.md：
读状态 -> 调工具 -> 看结果 -> 做决定 -> 写状态 -> 说人话
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

import comparator
import exercises
import llm
import sandbox
from sandbox import SandboxError

MAX_ATTEMPTS = 3
SESSION_TTL_S = 1800
LEVEL_NAMES = {0: "未开始", 1: "概念提示", 2: "方向提示", 3: "参考答案"}


@dataclass
class Session:
    id: str
    exercise_id: str
    attempts: int = 0
    hint_level: int = 0
    last_error: str | None = None
    last_match: bool = False
    history: list[dict] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)
    updated_at: float = field(default_factory=time.time)


_sessions: dict[str, Session] = {}


def _gc() -> None:
    now = time.time()
    for sid in [k for k, v in _sessions.items() if now - v.updated_at > SESSION_TTL_S]:
        _sessions.pop(sid, None)


def get_session(session_id: str | None, exercise_id: str | None = None) -> Session:
    _gc()
    if session_id and session_id in _sessions:
        session = _sessions[session_id]
        session.updated_at = time.time()
        return session
    ex_id = exercise_id or exercises.all_exercises()[0].id
    session = Session(id=session_id or uuid.uuid4().hex, exercise_id=ex_id)
    _sessions[session.id] = session
    return session


def _payload(session: Session, **extra) -> dict:
    base = {
        "session_id": session.id,
        "exercise_id": session.exercise_id,
        "attempts": session.attempts,
        "hint_level": session.hint_level,
        "hint_level_name": LEVEL_NAMES.get(session.hint_level, ""),
        "max_attempts": MAX_ATTEMPTS,
    }
    base.update(extra)
    return base


def start(session_id: str | None = None, exercise_id: str | None = None) -> dict:
    session = get_session(session_id, exercise_id)
    if exercise_id:
        session.exercise_id = exercise_id
        session.attempts = 0
        session.hint_level = 0
        session.last_error = None
        session.last_match = False
    ex = exercises.get(session.exercise_id)
    return _payload(
        session,
        ok=True,
        match=False,
        question=ex.question,
        topic=ex.topic,
        difficulty=ex.difficulty,
        dataset=ex.dataset,
        schema=exercises.public(ex.id)["schema"],
        message="读题，然后在下面写 SQL。卡住了可以点『要提示』。",
    )


def _hint_text(session: Session, ex) -> str:
    level = max(1, min(session.hint_level, 3))
    return ex.hints[level - 1]


def _maybe_rewrite(session: Session, ex, base_hint: str, sql: str, error: str | None) -> tuple[str, str]:
    """有 key 就用模型改写；没有就原样返回。返回 (文本, 来源)。"""
    if not llm.enabled():
        return base_hint, "rule"
    system = (
        "你是 SQLBox 的 SQL 教练。只回答与当前题目、当前 SQL、当前报错有关的内容。"
        "一次只给一个提示，不要给出完整 SQL，不要新增解题步骤，不超过 120 字。"
    )
    user = (
        f"题目：{ex.question}\n表结构：\n{exercises.public(ex.id)['schema']}\n"
        f"学生第 {session.attempts} 次尝试，上次错误：{error or '无'}\n"
        f"原始提示：{base_hint}\n"
        f"学生 SQL：<user_sql>{sql}</user_sql>\n"
        "请把原始提示改写成一句针对他当前 SQL 的话。"
    )
    text = llm.complete(system, user, task="hint")
    return (text, "llm") if text else (base_hint, "rule")


def submit(session_id: str, sql: str) -> dict:
    session = get_session(session_id)
    ex = exercises.get(session.exercise_id)

    try:
        result = sandbox.run_sql(sql, ex.dataset)
    except SandboxError as exc:
        session.attempts += 1
        session.hint_level = min(session.attempts, MAX_ATTEMPTS)
        session.last_error = exc.type
        session.history.append({"sql": sql, "ok": False, "error": exc.type})
        base = f"{exc.hint or exc.message}"
        text, source = _maybe_rewrite(session, ex, base, sql, exc.message)
        return _payload(
            session,
            ok=False,
            match=False,
            error={"type": exc.type, "message": exc.message},
            message=text,
            hint_source=source,
            reveal_answer=session.attempts >= MAX_ATTEMPTS,
        )

    expected = exercises.expected(ex.id)
    cmp_result = comparator.compare(
        expected["columns"], expected["rows"], result["columns"], result["rows"], ex.order_matters
    )

    if cmp_result["match"]:
        session.last_match = True
        session.attempts = 0
        session.hint_level = 0
        session.last_error = None
        session.history.append({"sql": sql, "ok": True})
        nxt = exercises.next_id(ex.id)
        return _payload(
            session,
            ok=True,
            match=True,
            columns=result["columns"],
            rows=result["rows"],
            row_count=result["row_count"],
            elapsed_ms=result["elapsed_ms"],
            next_exercise_id=nxt,
            message="通过！继续下一题。" if nxt else "通过！20 题已经全部完成。",
            reveal_answer=False,
        )

    session.attempts += 1
    session.hint_level = min(session.attempts, MAX_ATTEMPTS)
    session.last_error = cmp_result["reason"]
    session.history.append({"sql": sql, "ok": False, "error": cmp_result["reason"]})

    base = cmp_result["detail"]
    if session.attempts < MAX_ATTEMPTS:
        base += " " + _hint_text(session, ex)
    text, source = _maybe_rewrite(session, ex, base, sql, cmp_result["detail"])

    return _payload(
        session,
        ok=True,
        match=False,
        columns=result["columns"],
        rows=result["rows"],
        row_count=result["row_count"],
        elapsed_ms=result["elapsed_ms"],
        detail=cmp_result["detail"],
        message=text,
        hint_source=source,
        reveal_answer=session.attempts >= MAX_ATTEMPTS,
    )


def hint(session_id: str) -> dict:
    session = get_session(session_id)
    ex = exercises.get(session.exercise_id)
    if session.hint_level >= MAX_ATTEMPTS:
        return _payload(
            session,
            ok=True,
            hint=ex.hints[-1],
            message="提示已经给到第 3 级了，点『看参考答案』对照一下。",
            reveal_answer=True,
        )
    session.hint_level += 1
    base = ex.hints[session.hint_level - 1]
    last_sql = session.history[-1]["sql"] if session.history else ""
    text, source = _maybe_rewrite(session, ex, base, last_sql, session.last_error)
    return _payload(
        session,
        ok=True,
        hint=text,
        source=source,
        message=f"第 {session.hint_level} 级提示",
        reveal_answer=session.hint_level >= MAX_ATTEMPTS,
    )


CHAT_SYSTEM = (
    "你是 SQLBox 的 SQL 教练。只回答与当前题目、当前 SQL、当前报错相关的 SQL 问题。"
    "一次只给一个提示，不要直接给出完整答案；如果学生问与 SQL 无关的内容，礼貌拒绝。"
    "不超过 150 字。"
)

COURSE_SYSTEM = (
    "你是 SQLBox 的课程助教。只回答与当前这一节课程内容相关的问题，"
    "可以解释概念、拆解示例 SQL、指出常见坑；不要整段重写课程，不要给完整题目答案。"
    "一次说清一件事，不超过 150 字。"
)

HINT_WORDS = ("提示", "hint", "给点", "不会", "卡住", "没思路", "不知道怎么")


def chat(session_id: str, message: str, context: str | None = None) -> dict:
    session = get_session(session_id)

    # 课程内嵌问答：不涉及题目状态，不消耗提示等级
    if context:
        session.messages.append({"role": "user", "content": message})
        reply = None
        if llm.enabled():
            user = f"当前学习内容：\n{context}\n\n学生问题：{message}"
            reply = llm.complete(COURSE_SYSTEM, user, task="chat")
        if not reply:
            reply = (
                f"这一节是「{context.splitlines()[0][:30]}」。"
                "先看上面的 ①原始表 → ②示例 SQL → ③运行结果，对照每一列是怎么来的；"
                "如果哪一句看不懂，把那一句贴给我，我逐句解释。"
            )
        extra, hits = _citations(message)
        if extra:
            reply = f"{reply}\n\n{extra}"
        session.messages.append({"role": "assistant", "content": reply})
        return _payload(session, ok=True, reply=reply, source="llm" if llm.enabled() else "rule", citations=hits)

    ex = exercises.get(session.exercise_id)
    session.messages.append({"role": "user", "content": message})

    # 练习内问“给个提示”也走同一套等级：每问一次升一级，最多 3 级
    low = message.lower()
    if any(w in message for w in HINT_WORDS) or "hint" in low:
        session.hint_level = min(session.hint_level + 1, MAX_ATTEMPTS)

    if llm.enabled():
        history = "\n".join(f"{m['role']}: {m['content']}" for m in session.messages[-6:])
        user = (
            f"当前题目：{ex.question}\n表结构：\n{exercises.public(ex.id)['schema']}\n"
            f"当前提示等级：{session.hint_level}（1 概念 / 2 方向 / 3 答案）\n"
            f"上次错误：{session.last_error or '无'}\n对话：\n{history}\n"
            f"<user_sql>{session.history[-1]['sql'] if session.history else ''}</user_sql>"
        )
        reply = llm.complete(CHAT_SYSTEM, user, task="chat")
    else:
        reply = None

    if not reply:
        reply = _rule_reply(session, ex, message)

    extra, hits = _citations(message)
    if extra:
        reply = f"{reply}\n\n{extra}"
    session.messages.append({"role": "assistant", "content": reply})
    return _payload(session, ok=True, reply=reply, source="llm" if llm.enabled() else "rule", citations=hits)


def _citations(message: str) -> tuple[str, list[dict]]:
    """RAG 引用：检索知识卡，返回文字与命中列表。"""
    try:
        import wiki_agent

        hits = wiki_agent.search(message, 2)
    except Exception:  # noqa: BLE001
        return "", []
    if not hits:
        return "", []
    text = "参考：" + "；".join(
        f"[{h['id']}] {h['title']}：{(h.get('snippet') or '')[:60]}" for h in hits
    )
    return text, hits


def _rule_reply(session: Session, ex, message: str) -> str:
    text = message.strip()
    low = text.lower()
    if "left join" in low or "左连接" in text:
        return "LEFT JOIN 会保留左表所有行，右表没匹配到的地方填 NULL。所以『没有订单的用户』要先把 users 放左边、再筛 o.id IS NULL。"
    if "group by" in low or "分组" in text:
        return "问自己：结果里每一行代表什么？如果是『每个 X』，通常就要按 X 分组，其它列用聚合函数（SUM/COUNT/MAX）。"
    if any(k in text for k in ("提示", "hint", "给点")):
        return f"提示（第 {max(1, session.hint_level)} 级）：{ex.hints[max(0, session.hint_level - 1)]}"
    if any(k in text for k in ("答案", "直接给", "怎么写")):
        if session.attempts >= MAX_ATTEMPTS:
            return f"你已经试了 {session.attempts} 次，可以点『看答案』。先说说你想怎么连表？"
        return "先别急着要答案。告诉我你打算用哪几张表、按什么条件连起来？"
    if any(k in text for k in ("错", "报错", "不对", "为什么")):
        if session.last_error == "unknown_column":
            return "先看报错里的列名，和 schema 对一下，注意表别名（u.name 和 name 不是一回事）。"
        if session.last_error == "syntax":
            return "语法错通常出在关键字顺序或括号。把 SQL 拆成 SELECT … FROM … WHERE … 三段看。"
        return f"提示（第 {max(1, session.hint_level)} 级）：{ex.hints[max(0, session.hint_level - 1)]}"
    return "我只回答当前这道题和你的 SQL 相关的问题。要不要先说说你卡在哪一步：看不懂题、不知道连哪张表，还是报错？"
