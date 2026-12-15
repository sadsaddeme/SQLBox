"""面试模块：10 道真实面试风格的 SQL 题（窗口函数/聚合/日期/子查询）。

题库在 data/interview.json，启动时执行每条 reference_sql 生成标准答案；
任何一条跑不出来或结果为空，直接拒绝启动。
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import comparator
import llm
import question_agent
import sandbox
from sandbox import SandboxError

DATA = Path(__file__).resolve().parent / "data" / "interview.json"
TIME_LIMIT_S = 15 * 60
PASS_SCORE = 70

SECTION_BY_TOPIC = {
    "窗口函数": "第 6 节「聚合与 GROUP BY」",
    "聚合": "第 6 节「聚合与 GROUP BY」",
    "日期函数": "第 5 节「ORDER BY 与 LIMIT」",
    "子查询": "第 8 节「子查询入门」",
}

_bank: list[dict] = []
_expected: dict[str, dict] = {}
_loaded = False


def load(force: bool = False) -> list[dict]:
    global _bank, _expected, _loaded
    if _loaded and not force:
        return _bank

    payload = json.loads(DATA.read_text(encoding="utf-8"))
    bank = payload["questions"]
    if len(bank) < 20:
        raise RuntimeError(f"面试题库应至少 20 题，实际 {len(bank)}")
    if len({q['id'] for q in bank}) != len(bank):
        raise RuntimeError("面试题 id 有重复")

    expected: dict[str, dict] = {}
    for question in bank:
        try:
            result = sandbox.run_sql(question["reference_sql"], question.get("dataset", "shop"))
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"{question['id']}: 参考 SQL 执行失败 -> {exc}") from exc
        if result["row_count"] == 0:
            raise RuntimeError(f"{question['id']}: 参考 SQL 结果为空")
        expected[question["id"]] = result

    _bank, _expected, _loaded = bank, expected, True
    return _bank


def pool() -> list[str]:
    return [q["id"] for q in load()]


def get(question_id: str) -> dict:
    load()
    for question in _bank:
        if question["id"] == question_id:
            return question
    raise KeyError(question_id)


def start(question_id: str | None = None) -> dict:
    ids = pool()
    chosen = question_id if question_id in ids else random.choice(ids)
    question = get(chosen)
    dataset = question.get("dataset", "shop")
    return {
        "exercise_id": chosen,
        "question": question["question"],
        "topic": question["topic"],
        "difficulty": question["difficulty"],
        "dataset": dataset,
        "dataset_label": _dataset_label(dataset),
        "schema": sandbox.schema_summary(dataset),
        "time_limit_s": TIME_LIMIT_S,
        "started_at": __import__("time").time(),
        "total_score": 100,
        "pass_score": PASS_SCORE,
    }


def start_round(size: int = 3) -> dict:
    """一场面试：从困难题（≥3 星）里随机抽 3 题。"""
    import time
    import uuid

    load()
    hard = [q for q in _bank if int(q.get("difficulty", 3)) >= 3]
    if not hard:
        raise RuntimeError("面试题库为空")
    picked = random.sample(hard, k=min(size, len(hard)))

    return {
        "round_id": uuid.uuid4().hex,
        "questions": [
            {
                "exercise_id": q["id"],
                "question": q["question"],
                "topic": q["topic"],
                "difficulty": q["difficulty"],
                "dataset": q.get("dataset", "shop"),
                "dataset_label": _dataset_label(q.get("dataset", "shop")),
                "schema": sandbox.schema_summary(q.get("dataset", "shop")),
            }
            for q in picked
        ],
        "schema": sandbox.schema_summary(picked[0].get("dataset", "shop")) if picked else "",
        "time_limit_s": 30 * 60,
        "started_at": time.time(),
        "total_score": 100 * len(picked),
        "pass_score": PASS_SCORE,
    }


def _dataset_label(dataset: str) -> str:
    from datasets import label

    return label(dataset)


def grade_round(answers: list[dict]) -> dict:
    reports = [submit(a["exercise_id"], a["sql"], float(a.get("elapsed_s", 0))) for a in answers]
    total = sum(r.get("score", 0) for r in reports)
    average = round(total / len(reports)) if reports else 0
    return {
        "ok": True,
        "reports": reports,
        "total": total,
        "average": average,
        "count": len(reports),
        "passed": average >= PASS_SCORE,
    }


def _score_efficiency(sql: str, dataset: str = "shop") -> tuple[int, str]:
    plan = sandbox.explain(sql, dataset)
    if plan is None:
        return 12, "无法读取执行计划，按保守分计算。"
    joined = " ".join(plan).upper()
    scans = joined.count("SCAN")
    searches = joined.count("SEARCH")
    if scans == 0 and searches > 0:
        return 20, "全部走索引查找，效率好。"
    if scans <= 1:
        return 16, f"有 {scans} 处全表扫描，数据量大时会慢。"
    return 12, f"有 {scans} 处全表扫描，建议先过滤或利用索引。"


def _score_expression(sql: str) -> tuple[int, str]:
    score = 10
    notes: list[str] = []
    low = sql.lower()
    if " as " in low:
        score += 4
        notes.append("用了别名")
    if "\n" in sql.strip():
        score += 3
        notes.append("换了行")
    if "--" in sql:
        score += 3
        notes.append("有注释")
    return min(score, 20), ("、".join(notes) if notes else "能读，但可以更清晰：加别名、换行。")


def _score_edge(sql: str) -> tuple[int, str]:
    score = 6
    low = sql.lower()
    notes: list[str] = []
    if "is null" in low or "coalesce" in low or "nullif" in low:
        score += 5
        notes.append("考虑了空值")
    if "distinct" in low:
        score += 4
        notes.append("考虑了重复")
    if "limit" in low:
        score += 3
        notes.append("限制了行数")
    return min(score, 20), ("、".join(notes) if notes else "没看到对空值/重复/边界的处理。")


def _llm_notes(question: dict, sql: str, matched: bool) -> dict | None:
    """让模型只写评语，不改分数。"""
    if not llm.enabled():
        return None
    system = (
        "你是 SQL 面试官。只写评语，不改分数。"
        '只输出 JSON：{"expression":"...","edge":"..."}，每条不超过 60 字。'
    )
    user = (
        f"题目：{question['question']}\n"
        f"学生 SQL：<user_sql>{sql}</user_sql>\n"
        f"结果是否匹配：{matched}"
    )
    raw = llm.complete(system, user, task="interview_note")
    if not raw:
        return None
    try:
        start, end = raw.find("{"), raw.rfind("}") + 1
        data = json.loads(raw[start:end])
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def review(reports: list[dict]) -> str:
    """面试复盘：有 key 让模型写，没有就走规则。"""
    summary = [
        {
            "no": i + 1,
            "topic": r.get("topic"),
            "score": r.get("score"),
            "passed": r.get("passed"),
            "breakdown": r.get("breakdown"),
            "error": (r.get("error") or {}).get("message"),
            "note": (r.get("notes") or {}).get("correctness"),
        }
        for i, r in enumerate(reports)
    ]
    if llm.enabled():
        system = (
            "你是面试复盘教练。根据评分结果逐题写：第N题、考点、得分、具体原因（看 error/note），"
            "再给出 2 条以内整体建议。必须引用给定分数和原因，不要编造；不超过 200 字。"
        )
        user = "评分结果：" + json.dumps(summary, ensure_ascii=False)
        text = llm.complete(system, user, task="review")
        if text:
            return text
    lines = [f"- 本次 {len(reports)} 题，通过 {sum(1 for r in reports if r.get('passed'))} 题。"]
    for r in reports:
        if not r.get("passed"):
            lines.append(
                f"- {r.get('topic', '')}：{(r.get('notes') or {}).get('correctness', '')} "
                f"建议回看 {r.get('suggest_section', '')}"
            )
    return "\n".join(lines)


def submit(question_id: str, sql: str, elapsed_s: float = 0.0,
           question: dict | None = None, expected: dict | None = None) -> dict:
    if question is None:
        generated = question_agent.get(question_id)
        if generated:
            question = generated
            expected = generated["expected"]
        else:
            question = get(question_id)
            expected = _expected[question_id]

    if not sql or not sql.strip():
        return {
            "ok": True,
            "exercise_id": question_id,
            "question": question["question"],
            "match": False,
            "error": {"type": "empty", "message": "未作答"},
            "message": "这道题没有作答，按 0 分计。",
            "score": 0,
            "passed": False,
            "breakdown": {"correctness": 0, "efficiency": 0, "expression": 0, "edge": 0},
            "notes": {
                "correctness": "未作答（0 分）",
                "efficiency": "",
                "expression": "",
                "edge": "",
            },
            "topic": question.get("topic", "综合案例"),
            "difficulty": question.get("difficulty", 3),
            "suggest_section": "第 1 节「SELECT 基础」",
            "reference_sql": question["reference_sql"],
            "columns": [],
            "rows": [],
            "time_used_s": round(elapsed_s, 1),
        }

    dataset = question.get("dataset", "shop")
    try:
        result = sandbox.run_sql(sql, dataset)
    except SandboxError as exc:
        return {
            "ok": False,
            "exercise_id": question_id,
            "question": question["question"],
            "match": False,
            "error": {"type": exc.type, "message": exc.message},
            "message": exc.hint or exc.message,
            "score": 0,
            "passed": False,
            "breakdown": {"correctness": 0, "efficiency": 0, "expression": 0, "edge": 0},
            "notes": {
                "correctness": exc.message,
                "efficiency": "",
                "expression": "",
                "edge": "",
            },
            "topic": question.get("topic", "综合案例"),
            "difficulty": question.get("difficulty", 3),
            "suggest_section": SECTION_BY_TOPIC.get(
                question.get("topic"), "第 1 节「SELECT 基础」"
            ),
            "reference_sql": question["reference_sql"],
            "columns": [],
            "rows": [],
            "row_count": 0,
            "expected_row_count": expected["row_count"],
            "time_used_s": round(elapsed_s, 1),
        }

    cmp_result = comparator.compare(
        expected["columns"], expected["rows"], result["columns"], result["rows"], order_matters=False
    )

    correctness = 40 if cmp_result["match"] else 0
    efficiency, eff_note = _score_efficiency(sql, dataset)
    expression, expr_note = _score_expression(sql)
    edge, edge_note = _score_edge(sql)
    if not cmp_result["match"]:
        # 结果不对时其余维度只给过程分，避免答错还拿高分
        efficiency = min(efficiency, 8)
        expression = min(expression, 12)
        edge = min(edge, 10)
    extra = _llm_notes(question, sql, cmp_result["match"]) or {}
    expr_note = extra.get("expression") or expr_note
    edge_note = extra.get("edge") or edge_note
    total = correctness + efficiency + expression + edge

    return {
        "ok": True,
        "exercise_id": question_id,
        "question": question["question"],
        "match": cmp_result["match"],
        "error": None,
        "score": total,
        "passed": total >= PASS_SCORE,
        "breakdown": {
            "correctness": correctness,
            "efficiency": efficiency,
            "expression": expression,
            "edge": edge,
        },
        "notes": {
            "efficiency": eff_note,
            "expression": expr_note,
            "edge": edge_note,
            "correctness": "结果匹配。" if cmp_result["match"] else cmp_result["detail"],
        },
        "topic": question["topic"],
        "difficulty": question["difficulty"],
        "suggest_section": SECTION_BY_TOPIC.get(question["topic"], "第 1 节「SELECT 基础」"),
        "reference_sql": question["reference_sql"],
        "columns": result["columns"],
        "rows": result["rows"],
        "row_count": result["row_count"],
        "expected_row_count": expected["row_count"],
        "time_used_s": round(elapsed_s, 1),
        "message": "通过" if total >= PASS_SCORE else "未通过，按建议回看后再来一次。",
    }
