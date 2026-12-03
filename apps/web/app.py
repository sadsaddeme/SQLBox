"""SQLBox · AI SQL 教练（Streamlit MVP）。

四个模块：课程 / 练习 / 聊天 / 面试。
后端：services/sql-api（FastAPI + 只读 SQLite）。
"""
from __future__ import annotations

import time
import uuid

import pandas as pd
import streamlit as st

import api_client as api
import course_content

st.set_page_config(page_title="SQLBox · AI SQL 教练", page_icon="🧪", layout="wide")

# ---------------- 状态初始化 ----------------
defaults = {
    "session_id": uuid.uuid4().hex,
    "nav": "课程",
    "exercise_id": "select_01",
    "loaded_for": None,
    "exercise_data": None,
    "last_result": None,
    "last_hint": None,
    "last_sql": "",
    "solution": None,
    "solved": [],
    "messages": [],
    "course_example_result": None,
    "course_chats": {},
    "practice_chats": {},
    "iv_phase": "idle",
    "iv_data": None,
    "iv_started_at": 0.0,
    "iv_report": None,
    "user_id": None,
}
for key, value in defaults.items():
    st.session_state.setdefault(key, value)


def jump(page: str, exercise_id: str | None = None) -> None:
    # 不能直接改 st.session_state.nav（已被 radio 占用），用中转键
    st.session_state["_nav_target"] = page
    if exercise_id:
        st.session_state.exercise_id = exercise_id
        st.session_state.loaded_for = None
        st.session_state.last_result = None
        st.session_state.last_hint = None
        st.session_state.solution = None
    st.rerun()


def api_guard() -> None:
    if st.session_state.get("api_ok"):
        return
    try:
        info = api.health()
    except api.ApiError as exc:
        st.error(f"后端未启动。\n\n{exc}")
        st.code("powershell -ExecutionPolicy Bypass -File scripts/dev.ps1", language="powershell")
        st.stop()
    st.session_state.api_ok = True
    st.session_state.api_info = info
    items = api.exercises()["items"]
    st.session_state.exercise_ids = [item["id"] for item in items]
    st.session_state.exercise_meta = {item["id"]: item for item in items}


# ---------------- 侧边栏 ----------------


def sidebar() -> None:
    with st.sidebar:
        st.markdown("## 🧪 SQLBox")
        st.caption("AI SQL 教练 · MVP")

        if "_nav_target" in st.session_state:
            st.session_state.nav = st.session_state.pop("_nav_target")

        st.radio("导航", ["课程", "练习", "聊天", "面试"], key="nav", label_visibility="collapsed")

        st.divider()
        solved = len(st.session_state.solved)
        total = len(st.session_state.get("exercise_ids") or []) or 36
        st.progress(min(solved / max(total, 1), 1.0), text=f"已通过 {solved} / {total} 题")
        info = st.session_state.get("api_info") or {}
        st.caption(f"题库 {info.get('exercises', '?')} 题 · 模型 {info.get('llm', '?')}")
        if st.button("重置本次进度", use_container_width=True):
            st.session_state.clear()
            st.rerun()


# ---------------- 课程 ----------------


def _preview(dataset: str = "shop") -> dict:
    cache = st.session_state.setdefault("preview_cache", {})
    if dataset not in cache:
        try:
            cache[dataset] = api.preview(5, dataset)["tables"]
        except api.ApiError:
            cache[dataset] = {}
    return cache[dataset]


def _course_result(sql: str, dataset: str = "shop") -> dict:
    cache = st.session_state.setdefault("course_results", {})
    key = f"{dataset}:{sql}"
    if key not in cache:
        cache[key] = api.run_sql(sql, dataset)
    return cache[key]


def page_course() -> None:
    st.subheader(f"课程 · {len(course_content.SECTIONS)} 节 · 每节都是「原表 → SQL → 结果」")
    sections = course_content.SECTIONS
    labels = [s["title"] for s in sections]

    if "_course_target" in st.session_state:
        st.session_state.course_index = st.session_state.pop("_course_target")
    current = st.selectbox(
        "章节",
        range(len(sections)),
        format_func=lambda i: labels[i],
        label_visibility="collapsed",
        key="course_index",
    )
    section = sections[current]
    dataset = section.get("dataset", "shop")
    dataset_label = {"shop": "电商订单", "school": "学生成绩", "hr": "部门薪资"}.get(dataset, dataset)

    top = st.columns([1, 1, 4, 2])
    if top[0].button("← 上一节", use_container_width=True, disabled=current == 0):
        st.session_state["_course_target"] = current - 1
        st.rerun()
    if top[1].button("下一节 →", use_container_width=True, disabled=current == len(sections) - 1):
        st.session_state["_course_target"] = current + 1
        st.rerun()
    top[2].markdown(f"##### {section['title']} · {section['summary']}")
    top[3].caption(f"数据集：{dataset_label}")

    st.markdown(section["body"])

    left, right = st.columns([1, 1], gap="large")
    with left:
        st.markdown("#### ① 原始表")
        preview = _preview(dataset)
        tabs = st.tabs(section["tables"])
        for tab, table in zip(tabs, section["tables"]):
            with tab:
                if table in preview:
                    st.dataframe(
                        pd.DataFrame(preview[table]["rows"], columns=preview[table]["columns"]).fillna("—"),
                        hide_index=True,
                        height=220,
                    )
                    st.caption(f"{table} · 前 5 行")
                else:
                    st.caption("数据未加载")

    with right:
        st.markdown("#### ② 示例 SQL")
        st.code(section["sql"], language="sql")

        st.markdown("#### ③ 运行结果")
        result = _course_result(section["sql"], dataset)
        if result.get("ok"):
            st.dataframe(
                pd.DataFrame(result["rows"], columns=result["columns"]),
                hide_index=True,
                height=260,
            )
            st.caption(f"{result['row_count']} 行 · 自动运行，不需要你输入")
        else:
            st.error((result.get("error") or {}).get("message", "执行失败"))

    st.markdown("#### ④ 问这一节")
    chats = st.session_state.course_chats.setdefault(section["key"], [])
    for item in chats[-4:]:
        who = "你" if item["role"] == "user" else "教练"
        st.markdown(f"**{who}**：{item['content']}")
    with st.form(key=f"ask_course_{section['key']}", clear_on_submit=True):
        question = st.text_input(
            "这一节哪里不懂？",
            label_visibility="collapsed",
            placeholder="比如：为什么这里要 GROUP BY？",
        )
        asked = st.form_submit_button("发送")
    if asked and question.strip():
        context = f"{section['title']}\n{section['body'][:300]}\n示例 SQL：{section['sql']}"
        reply = api.agent_chat(st.session_state.session_id, question, context=context)
        chats.append({"role": "user", "content": question})
        chats.append({"role": "assistant", "content": reply.get("reply", "")})
        st.rerun()

    st.markdown("#### 去练一练")
    ex_cols = st.columns(min(4, max(1, len(section["exercises"]))))
    for col, ex_id in zip(ex_cols, section["exercises"]):
        if col.button(f"去做 {ex_id}", key=f"go_{ex_id}", use_container_width=True):
            jump("练习", ex_id)


# ---------------- 练习 ----------------


def _result_summary(result: dict | None) -> None:
    if not result:
        st.caption("提交后，这里显示你的执行结果概览。")
        return
    if result.get("match"):
        st.success(f"✅ 通过 · {result.get('row_count', 0)} 行 · {result.get('elapsed_ms', 0)} ms")
    elif result.get("error"):
        st.error(f"🔴 执行出错：{result['error']['message']}")
    else:
        st.warning(f"🟡 还不对：{result.get('detail') or '结果不一致'}")
        st.caption(f"{result.get('row_count', 0)} 行 · {result.get('elapsed_ms', 0)} ms")
    if result.get("rows"):
        preview_rows = result["rows"][:5]
        st.dataframe(
            pd.DataFrame(preview_rows, columns=result["columns"]),
            use_container_width=True,
            hide_index=True,
            height=180,
        )
        if result.get("row_count", 0) > 5:
            st.caption(f"仅显示前 5 行，共 {result['row_count']} 行")


def _collections(user_id: str, ids: list[str]) -> None:
    favorites = api.favorites(user_id)
    wrong_items = api.wrong_list(user_id)
    left, right = st.columns(2)
    with left:
        with st.expander(f"⭐ 收藏夹（{len(favorites)}）", expanded=False):
            if not favorites:
                st.caption("看到好题点右上角「☆ 收藏」。")
            for eid in favorites:
                if st.button(eid, key=f"fav_{eid}", use_container_width=True):
                    jump("练习", eid)
    with right:
        with st.expander(f"❌ 错题集（{len(wrong_items)}）", expanded=False):
            if not wrong_items:
                st.caption("做错会自动进来，做对后自动移出。")
            for item in wrong_items:
                eid = item["exercise_id"]
                row = st.columns([3, 1])
                if row[0].button(f"{eid} · 错 {item['times']} 次", key=f"wrong_{eid}", use_container_width=True):
                    jump("练习", eid)
                if row[1].button("移除", key=f"rm_{eid}", use_container_width=True):
                    api.wrong_clear(user_id, eid)
                    st.rerun()


def page_practice() -> None:
    exercise_id = st.session_state.exercise_id

    if st.session_state.loaded_for != exercise_id:
        try:
            st.session_state.exercise_data = api.agent_start(st.session_state.session_id, exercise_id)
        except api.ApiError as exc:
            st.error(str(exc))
            st.stop()
        st.session_state.loaded_for = exercise_id
        st.session_state.last_result = None
        st.session_state.last_hint = None
        st.session_state.solution = None

    data = st.session_state.exercise_data or {}
    ids = st.session_state.get("exercise_ids") or [exercise_id]
    index = ids.index(exercise_id) + 1 if exercise_id in ids else 1
    uid = st.session_state.user_id
    favorites = api.favorites(uid)

    head = st.columns([4, 1, 1])
    head[0].markdown(f"### 第 {index} / {len(ids)} 题 · {data.get('topic', '')}")
    head[1].metric("难度", "★" * data.get("difficulty", 1) + "☆" * max(0, 4 - data.get("difficulty", 1)))
    favorite_label = "★ 已收藏" if exercise_id in favorites else "☆ 收藏"
    if head[2].button(favorite_label, use_container_width=True):
        api.favorite_toggle(uid, exercise_id)
        st.rerun()

    st.markdown(f"### {data.get('question', '')}")
    if st.session_state.last_hint:
        st.info(f"💡 {st.session_state.last_hint}")
    elif data.get("hint_level", 0) > 0 and data.get("hints"):
        st.info(f"💡 {data['hints'][data['hint_level'] - 1]}")

    meta = st.session_state.get("exercise_meta", {})
    dataset = data.get("dataset", meta.get(exercise_id, {}).get("dataset", "shop"))
    datasets = st.session_state.get("api_info", {}).get("datasets") or [{"key": "shop", "label": "电商订单"}]
    ds_labels = {item["key"]: item["label"] for item in datasets}
    ds_keys = [item["key"] for item in datasets]
    ds_index = ds_keys.index(dataset) if dataset in ds_keys else 0

    f_ds, f_topic, f_item = st.columns([1, 1, 2])
    picked_ds = f_ds.selectbox(
        "数据集",
        ds_keys,
        index=ds_index,
        format_func=lambda k: ds_labels.get(k, k),
        key=f"ds_filter_{exercise_id}",
        label_visibility="collapsed",
    )
    if picked_ds != dataset:
        first = next((i for i in ids if meta.get(i, {}).get("dataset") == picked_ds), None)
        if first:
            jump("练习", first)

    topics = ["全部"] + list(
        dict.fromkeys(meta[i]["topic"] for i in ids if i in meta and meta[i].get("dataset") == dataset)
    )
    topic = f_topic.selectbox("类型", topics, key="topic_filter", label_visibility="collapsed")
    pool = [
        i
        for i in ids
        if meta.get(i, {}).get("dataset") == dataset
        and (topic == "全部" or meta.get(i, {}).get("topic") == topic)
    ]
    choice = f_item.selectbox(
        "题目",
        pool,
        index=pool.index(exercise_id) if exercise_id in pool else 0,
        format_func=lambda x: (
            f"{x} · {meta.get(x, {}).get('topic', '')} · "
            f"{'★' * meta.get(x, {}).get('difficulty', 1)}"
            f"{'☆' * max(0, 4 - meta.get(x, {}).get('difficulty', 1))}"
        ),
        key=f"pick_{exercise_id}",
        label_visibility="collapsed",
    )
    if choice != exercise_id:
        jump("练习", choice)

    st.divider()

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(f"#### 📊 数据预览 · {ds_labels.get(dataset, dataset)}")
        preview = _preview(dataset)
        if preview:
            tabs = st.tabs(list(preview.keys()))
            for tab, name in zip(tabs, preview.keys()):
                with tab:
                    st.dataframe(
                        pd.DataFrame(preview[name]["rows"], columns=preview[name]["columns"]).fillna("—"),
                        hide_index=True,
                        height=200,
                    )
        else:
            st.caption("数据未加载")
        with st.expander("📋 表结构"):
            st.code(data.get("schema", ""), language="text")

    with right:
        st.markdown("#### 📈 你的结果概览")
        _result_summary(st.session_state.last_result)

    with st.form(key=f"form_{exercise_id}"):
        meta_row = st.columns([3, 1, 1])
        meta_row[0].markdown("**你的 SQL**")
        meta_row[1].caption(f"尝试 {data.get('attempts', 0)} / {data.get('max_attempts', 3)}")
        level = int(data.get("hint_level", 0) or 0)
        meta_row[2].caption(f"提示 Lv.{level}" if level else "提示 —")
        sql = st.text_area(
            "你的 SQL",
            height=200,
            key=f"sql_{exercise_id}",
            placeholder="SELECT ...",
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button("提交", type="primary")

    if submitted:
        if not sql.strip():
            st.warning("先写一句 SQL。")
        else:
            result = api.agent_submit(st.session_state.session_id, sql, uid)
            st.session_state.last_result = result
            st.session_state.last_sql = sql
            if st.session_state.exercise_data:
                st.session_state.exercise_data.update(
                    {
                        "attempts": result.get("attempts", 0),
                        "hint_level": result.get("hint_level", 0),
                        "hint_level_name": result.get("hint_level_name", ""),
                    }
                )
            if result.get("match"):
                st.session_state.last_hint = None
            if result.get("match") and exercise_id not in st.session_state.solved:
                st.session_state.solved.append(exercise_id)
            st.rerun()

    cols = st.columns(3)
    if cols[0].button("要提示", use_container_width=True):
        hint = api.agent_hint(st.session_state.session_id)
        st.session_state.last_hint = hint.get("hint") or hint.get("message")
        if st.session_state.exercise_data:
            st.session_state.exercise_data["hint_level"] = hint.get("hint_level", 0)
            st.session_state.exercise_data["hint_level_name"] = hint.get("hint_level_name", "")
        st.rerun()

    reveal = (st.session_state.last_result or {}).get("reveal_answer", False)
    if cols[1].button("看答案", use_container_width=True, disabled=not reveal):
        st.session_state.solution = api.solution(exercise_id)
        st.rerun()

    if cols[2].button("下一题", use_container_width=True):
        nxt = (st.session_state.last_result or {}).get("next_exercise_id")
        if not nxt and exercise_id in ids and ids.index(exercise_id) + 1 < len(ids):
            nxt = ids[ids.index(exercise_id) + 1]
        if nxt:
            jump("练习", nxt)
        else:
            st.toast("已经是最后一题了")

    _collections(uid, ids)

    with st.expander("💬 问教练（每题最多 3 级提示）", expanded=False):
        chats = st.session_state.practice_chats.setdefault(exercise_id, [])
        for item in chats[-4:]:
            who = "你" if item["role"] == "user" else "教练"
            st.markdown(f"**{who}**：{item['content']}")

        ask_cols = st.columns(2)
        if ask_cols[0].button("给个提示", key=f"ask_hint_{exercise_id}", use_container_width=True):
            hint = api.agent_hint(st.session_state.session_id)
            text = hint.get("hint") or hint.get("message") or ""
            chats.append({"role": "user", "content": "给个提示"})
            chats.append({"role": "assistant", "content": f"（第 {hint.get('hint_level', 1)} 级）{text}"})
            if st.session_state.exercise_data:
                st.session_state.exercise_data["hint_level"] = hint.get("hint_level", 0)
                st.session_state.exercise_data["hint_level_name"] = hint.get("hint_level_name", "")
            st.rerun()

        if ask_cols[1].button("我错在哪", key=f"ask_err_{exercise_id}", use_container_width=True):
            reply = api.agent_chat(st.session_state.session_id, "我错在哪？")
            chats.append({"role": "user", "content": "我错在哪？"})
            chats.append({"role": "assistant", "content": reply.get("reply", "")})
            st.rerun()

        if st.button("🧭 看 Agent 怎么想的（工具调用轨迹）", key=f"trace_{exercise_id}", use_container_width=True):
            try:
                trace_result = api.agent_trace(
                    goal="帮我定位这道题的错误并给下一步建议",
                    exercise_id=exercise_id,
                    sql=st.session_state.get("last_sql") or None,
                    dataset=data.get("dataset", "shop"),
                )
                st.session_state[f"trace_{exercise_id}"] = trace_result
            except api.ApiError as exc:
                st.warning(str(exc))

        trace_result = st.session_state.get(f"trace_{exercise_id}")
        if trace_result:
            st.caption(f"规划器：{trace_result.get('planner')} · {trace_result.get('steps')} 步")
            st.success(trace_result.get("answer", ""))
            st.dataframe(
                pd.DataFrame(trace_result.get("trace", [])),
                use_container_width=True,
                hide_index=True,
                height=200,
            )

        with st.form(key=f"ask_form_{exercise_id}", clear_on_submit=True):
            question = st.text_input(
                "问点什么",
                label_visibility="collapsed",
                placeholder="比如：为什么这里要 LEFT JOIN？",
            )
            sent = st.form_submit_button("发送")
        if sent and question.strip():
            reply = api.agent_chat(st.session_state.session_id, question)
            chats.append({"role": "user", "content": question})
            chats.append({"role": "assistant", "content": reply.get("reply", "")})
            st.rerun()

    if st.session_state.solution:
        sol = st.session_state.solution
        with st.expander("📖 参考答案", expanded=True):
            st.code(sol["reference_sql"], language="sql")
            st.dataframe(
                pd.DataFrame(sol["rows"], columns=sol["columns"]), use_container_width=True, hide_index=True
            )


# ---------------- 聊天 ----------------


def _ask(text: str) -> None:
    st.session_state.messages.append({"role": "user", "content": text})
    try:
        reply = api.agent_chat(st.session_state.session_id, text)
        content = reply.get("reply", "")
    except api.ApiError as exc:
        content = f"（后端不可用：{exc}）"
    st.session_state.messages.append({"role": "assistant", "content": content})
    st.rerun()


def page_chat() -> None:
    data = st.session_state.get("exercise_data") or {}
    st.subheader("聊天 · 只聊当前这道题")
    st.caption(f"正在讨论：{st.session_state.exercise_id} · {data.get('topic', '')}")
    if data.get("question"):
        st.info(f"当前题目：{data['question']}")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    quick = st.columns(3)
    for col, text in zip(quick, ["我的 SQL 错在哪？", "给个提示", "为什么这里要 GROUP BY？"]):
        if col.button(text, use_container_width=True):
            _ask(text)

    prompt = st.chat_input("问点什么，比如：为什么这里要连表？")
    if prompt:
        _ask(prompt)


# ---------------- 面试 ----------------


@st.fragment(run_every=1.0)
def _timer(started_at: float, limit_s: int) -> None:
    left = max(0, int(limit_s - (time.time() - started_at)))
    st.metric("⏱ 剩余时间", f"{left // 60:02d}:{left % 60:02d}")


def _single_report(report: dict) -> None:
    left, right = st.columns([1, 2], gap="large")
    with left:
        st.metric("得分", f"{report.get('score', 0)} / 100", "通过" if report.get("passed") else "未通过")
        st.caption(
            f"{report.get('topic', '')} · 难度 {report.get('difficulty', '-')} · "
            f"用时 {report.get('time_used_s', 0)} 秒"
        )
    with right:
        breakdown = report.get("breakdown") or {}
        for label, key, full in [
            ("正确性", "correctness", 40),
            ("效率", "efficiency", 20),
            ("表达", "expression", 20),
            ("边界", "edge", 20),
        ]:
            st.progress(breakdown.get(key, 0) / full, text=f"{label} {breakdown.get(key, 0)} / {full}")

    notes = report.get("notes") or {}
    for label, key in [("正确性", "correctness"), ("效率", "efficiency"), ("表达", "expression"), ("边界", "edge")]:
        if notes.get(key):
            st.markdown(f"- **{label}**：{notes[key]}")
    st.info(f"建议回看：{report.get('suggest_section', '第 1 节')}")
    with st.expander("📖 参考答案"):
        st.code(report.get("reference_sql", ""), language="sql")


def page_interview() -> None:
    phase = st.session_state.iv_phase

    if phase == "idle":
        st.subheader("面试模式")
        st.markdown(
            """
- 题库 **61 道，全部是困难题**（3–4 星，与练习不重复）
- **一场面试 = 困难题随机 3 道**，限时 30 分钟
- 也可以让 **出题 agent 按你的错题/收藏生成同考点变式**
- 评分：正确性 40 / 效率 20 / 表达 20 / 边界 20
"""
        )
        actions = st.columns(2)
        if actions[0].button("开始面试（3 道困难题）", type="primary", use_container_width=True):
            st.session_state.iv_data = api.interview_round_start()
            st.session_state.iv_started_at = time.time()
            st.session_state.iv_phase = "running"
            st.rerun()
        if actions[1].button("🤖 按我的错题生成一道", use_container_width=True):
            generated = api.interview_generate(st.session_state.get("user_id"))
            if generated.get("ok"):
                st.session_state.iv_data = generated
                st.session_state.iv_started_at = time.time()
                st.session_state.iv_phase = "running"
                st.rerun()
            else:
                st.warning((generated.get("error") or {}).get("message", "生成失败，再试一次。"))
        return

    if phase == "running":
        data = st.session_state.iv_data or {}
        if data.get("questions"):
            top = st.columns([1, 2, 1])
            with top[0]:
                _timer(st.session_state.iv_started_at, data.get("time_limit_s", 1800))
            top[1].markdown("### 面试 · 3 题（易 → 中 → 难）")
            if top[2].button("放弃", use_container_width=True):
                st.session_state.iv_phase = "idle"
                st.rerun()

            questions = data["questions"]
            with st.form("round_form"):
                tabs = st.tabs(
                    [f"第 {i + 1} 题 · {'★' * q['difficulty']}" for i, q in enumerate(questions)]
                )
                for tab, question in zip(tabs, questions):
                    with tab:
                        st.caption(f"{question.get('dataset_label', '')} · {question.get('topic', '')}")
                        st.markdown(f"**{question['question']}**")
                        st.text_area(
                            "你的 SQL",
                            height=200,
                            key=f"iv_{question['exercise_id']}",
                            placeholder="SELECT ...",
                        )
                        with st.expander("📋 表结构"):
                            st.code(question.get("schema", data.get("schema", "")), language="text")
                submitted = st.form_submit_button("提交全部并评分", type="primary")

            if submitted:
                answers = [
                    {
                        "exercise_id": question["exercise_id"],
                        "sql": st.session_state.get(f"iv_{question['exercise_id']}", ""),
                        "elapsed_s": time.time() - st.session_state.iv_started_at,
                    }
                    for question in questions
                ]
                st.session_state.iv_report = api.interview_round_submit(answers)
                st.session_state.iv_phase = "done"
                st.rerun()
            return

        # 单题（AI 生成）
        top = st.columns([1, 2, 1])
        with top[0]:
            _timer(st.session_state.iv_started_at, data.get("time_limit_s", 900))
        top[1].markdown("### 面试题 · AI 生成")
        if data.get("reason"):
            st.caption(f"生成依据：{data['reason']} · 数据集：{data.get('dataset', 'shop')}")
        if top[2].button("放弃", use_container_width=True):
            st.session_state.iv_phase = "idle"
            st.rerun()

        st.markdown(f"**{data.get('question', '')}**")
        with st.expander("📋 表结构"):
            st.code(data.get("schema", ""), language="text")
        with st.form("interview_form"):
            sql = st.text_area("你的 SQL", height=220, key="iv_sql")
            submitted = st.form_submit_button("提交并评分", type="primary")
        if submitted:
            elapsed = time.time() - st.session_state.iv_started_at
            st.session_state.iv_report = api.interview_submit(data.get("exercise_id", ""), sql, elapsed)
            st.session_state.iv_phase = "done"
            st.rerun()
        return

    report = st.session_state.iv_report or {}
    if not report.get("ok"):
        st.subheader("面试报告")
        st.error(f"评分失败：{(report.get('error') or {}).get('message', '未知错误')}")
        if st.button("重新开始"):
            st.session_state.iv_phase = "idle"
            st.rerun()
        return

    st.subheader("面试报告")
    if report.get("reports"):
        left, right = st.columns([1, 2], gap="large")
        with left:
            st.metric("平均分", f"{report.get('average', 0)} / 100", "通过" if report.get("passed") else "未通过")
            st.caption(f"{report.get('count', 0)} 题 · 总分 {report.get('total', 0)}")
        with right:
            for i, item in enumerate(report["reports"], 1):
                st.progress(
                    item.get("score", 0) / 100,
                    text=f"第 {i} 题 · {item.get('topic', '')} · {item.get('score', 0)} 分",
                )
        for i, item in enumerate(report["reports"], 1):
            with st.expander(f"第 {i} 题 · {item.get('topic', '')} · {item.get('score', 0)} 分", expanded=(i == 1)):
                st.markdown(f"**{item.get('question', '')}**")
                _single_report(item)
    else:
        _single_report(report)

    cols = st.columns(2)
    if cols[0].button("再面一次", use_container_width=True):
        st.session_state.iv_phase = "idle"
        st.session_state.iv_report = None
        st.rerun()
    if cols[1].button("去练习同类题", use_container_width=True):
        jump("练习", report.get("exercise_id") or st.session_state.exercise_id)


# ---------------- 入口 ----------------

api_guard()

# 匿名用户 id：写进 URL（?uid=xxx），刷新不变；换浏览器就是另一个人
_qp_uid = st.query_params.get("uid")
if _qp_uid:
    st.session_state.user_id = _qp_uid
elif not st.session_state.get("user_id"):
    _new_uid = uuid.uuid4().hex[:10]
    st.session_state.user_id = _new_uid
    st.query_params["uid"] = _new_uid

# 支持深链：?ex=join_03 直接打开某道题
_qp_ex = st.query_params.get("ex")
if _qp_ex and _qp_ex in (st.session_state.get("exercise_ids") or []) and st.session_state.get("_qp_applied") != _qp_ex:
    st.session_state["_qp_applied"] = _qp_ex
    st.session_state.exercise_id = _qp_ex
    st.session_state.loaded_for = None
    st.session_state["_nav_target"] = "练习"

sidebar()

PAGES = {"课程": page_course, "练习": page_practice, "聊天": page_chat, "面试": page_interview}
PAGES[st.session_state.nav]()
