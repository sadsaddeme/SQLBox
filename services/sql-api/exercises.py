"""题库加载与标准答案预编译。

规则：启动时执行每条 reference_sql，失败或结果为空 -> 直接抛错（拒绝启动）。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from sandbox import run_sql, schema_summary

DATA_DIR = Path(__file__).resolve().parent / "data"


@dataclass(frozen=True)
class Exercise:
    id: str
    topic: str
    difficulty: int
    question: str
    reference_sql: str
    hints: list[str]
    order_matters: bool
    dataset: str = "shop"
    mysql_sql: str = ""


_exercises: list[Exercise] = []
_by_id: dict[str, Exercise] = {}
_expected: dict[str, dict] = {}
_loaded = False


def load(force: bool = False) -> list[Exercise]:
    global _loaded, _exercises, _by_id, _expected
    if _loaded and not force:
        return _exercises

    payload = json.loads((DATA_DIR / "exercises.json").read_text(encoding="utf-8"))
    exercises: list[Exercise] = []
    for item in payload["exercises"]:
        hints = [str(h).strip() for h in item["hints"]]
        if len(hints) != 3:
            raise RuntimeError(f"{item['id']}: hints 必须是 3 条")
        exercises.append(
            Exercise(
                id=item["id"],
                topic=item["topic"],
                difficulty=int(item["difficulty"]),
                question=item["question"].strip(),
                reference_sql=item["reference_sql"].strip(),
                hints=hints,
                order_matters=bool(item.get("order_matters", False)),
                dataset=item.get("dataset", "shop"),
                mysql_sql=(item.get("mysql_sql") or "").strip(),
            )
        )

    if len({e.id for e in exercises}) != len(exercises):
        raise RuntimeError("题目 id 有重复")

    expected: dict[str, dict] = {}
    for ex in exercises:
        try:
            result = run_sql(ex.reference_sql, ex.dataset)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"{ex.id}: reference_sql 执行失败 -> {exc}") from exc
        if result["row_count"] == 0:
            raise RuntimeError(f"{ex.id}: reference_sql 结果为空，题目有问题")
        expected[ex.id] = result

    _exercises = exercises
    _by_id = {e.id: e for e in exercises}
    _expected = expected
    _loaded = True
    return _exercises


def all_exercises() -> list[Exercise]:
    return load()


def register(ex: Exercise, expected_result: dict) -> None:
    """注册一道运行时生成的题（查缺补漏用），使其可被 start/execute 使用。"""
    load()
    _exercises.append(ex)
    _by_id[ex.id] = ex
    _expected[ex.id] = expected_result


def get(exercise_id: str) -> Exercise:
    load()
    if exercise_id not in _by_id:
        raise KeyError(exercise_id)
    return _by_id[exercise_id]


def expected(exercise_id: str) -> dict:
    load()
    return _expected[exercise_id]


def public(exercise_id: str) -> dict:
    ex = get(exercise_id)
    return {
        "id": ex.id,
        "topic": ex.topic,
        "difficulty": ex.difficulty,
        "question": ex.question,
        "hints": ex.hints,
        "order_matters": ex.order_matters,
        "dataset": ex.dataset,
        "dialect": "sqlite" if ex.mysql_sql else "mysql",
        "schema": schema_summary(ex.dataset),
    }


def solution(exercise_id: str) -> dict:
    ex = get(exercise_id)
    exp = expected(exercise_id)
    return {
        "id": ex.id,
        "dataset": ex.dataset,
        "reference_sql": ex.reference_sql,
        "mysql_sql": ex.mysql_sql,
        "columns": exp["columns"],
        "rows": exp["rows"],
    }


def next_id(exercise_id: str) -> str | None:
    ids = [e.id for e in load()]
    try:
        idx = ids.index(exercise_id)
    except ValueError:
        return ids[0] if ids else None
    return ids[idx + 1] if idx + 1 < len(ids) else None
