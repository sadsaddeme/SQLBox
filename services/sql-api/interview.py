"""面试模块：抽题、计时、rubric 评分、报告。"""
from __future__ import annotations

import random
import time

import comparator
import exercises
import sandbox
from sandbox import SandboxError

TIME_LIMIT_S = 15 * 60
PASS_SCORE = 70

SECTION_BY_TOPIC = {
    "SELECT / WHERE": "第 3 节「WHERE 过滤」",
    "ORDER BY / LIMIT": "第 5 节「ORDER BY 与 LIMIT」",
    "GROUP BY / HAVING": "第 1 节「SELECT 基础」+ 聚合练习",
    "JOIN": "第 1 节「SELECT 基础」+ 多表练习",
    "子查询": "第 1 节「SELECT 基础」+ 子查询练习",
}


def pool() -> list[str]:
    return [e.id for e in exercises.all_exercises() if e.difficulty >= 2][:10]


def start(exercise_id: str | None = None) -> dict:
    ids = pool()
    chosen = exercise_id if exercise_id in ids else random.choice(ids)
    ex = exercises.get(chosen)
    return {
        "exercise_id": chosen,
        "question": ex.question,
        "topic": ex.topic,
        "difficulty": ex.difficulty,
        "schema": exercises.public(chosen)["schema"],
        "time_limit_s": TIME_LIMIT_S,
        "started_at": time.time(),
        "total_score": 100,
        "pass_score": PASS_SCORE,
    }


def _score_efficiency(sql: str) -> tuple[int, str]:
    plan = sandbox.explain(sql)
    if plan is None:
        return 12, "无法读取执行计划，按保守分计算。"
    joined = " ".join(plan).upper()
    scans = joined.count("SCAN")
    searches = joined.count("SEARCH")
    if scans == 0 and searches > 0:
        return 20, "全部走索引查找，效率好。"
    if scans <= 1:
        return 16, f"有 {scans} 处全表扫描，数据量大时会慢。"
    return 12, f"有 {scans} 处全表扫描，建议加索引列或先过滤。"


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
    if "is null" in low or "coalesce" in low:

        score += 5
        notes.append("考虑了空值")
    if "distinct" in low:
        score += 4
        notes.append("考虑了重复")
    if "limit" in low:
        score += 3
        notes.append("限制了行数")
    return min(score, 20), ("、".join(notes) if notes else "没看到对空值/重复/边界的处理。")


def submit(exercise_id: str, sql: str, elapsed_s: float = 0.0) -> dict:
    ex = exercises.get(exercise_id)
    try:
        result = sandbox.run_sql(sql)
        error = None
    except SandboxError as exc:
        return {
            "ok": False,
            "match": False,
            "error": {"type": exc.type, "message": exc.message},
            "message": exc.hint or exc.message,
            "score": 0,
            "breakdown": {"correctness": 0, "efficiency": 0, "expression": 0, "edge": 0},
            "passed": False,
        }

    expected = exercises.expected(ex.id)
    cmp_result = comparator.compare(
        expected["columns"], expected["rows"], result["columns"], result["rows"], ex.order_matters
    )

    correctness = 40 if cmp_result["match"] else 0
    efficiency, eff_note = _score_efficiency(sql)
    expression, expr_note = _score_expression(sql)
    edge, edge_note = _score_edge(sql)
    if not cmp_result["match"]:
        # 结果不对时，其余维度只给"过程分"，避免答错还拿高分
        efficiency = min(efficiency, 8)
        expression = min(expression, 12)
        edge = min(edge, 10)
    total = correctness + efficiency + expression + edge

    return {
        "ok": True,
        "exercise_id": ex.id,
        "question": ex.question,
        "match": cmp_result["match"],
        "error": error,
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
        "topic": ex.topic,
        "suggest_section": SECTION_BY_TOPIC.get(ex.topic, "第 1 节「SELECT 基础」"),
        "reference_sql": ex.reference_sql,
        "columns": result["columns"],
        "rows": result["rows"],
        "time_used_s": round(elapsed_s, 1),
        "message": "通过" if total >= PASS_SCORE else "未通过，按建议回看后再来一次。",
    }
