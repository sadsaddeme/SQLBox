"""20 题自检：可执行、非空、结果确定、分布正确、排序声明一致。"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

from sandbox import run_sql  # noqa: E402

import re

DATA = ROOT / "services" / "sql-api" / "data" / "exercises.json"
MIN_PER_TOPIC = {
    "SELECT / WHERE": 12,
    "ORDER BY / LIMIT": 6,
    "GROUP BY / HAVING": 10,
    "JOIN": 14,
    "子查询": 10,
    "函数与 CASE": 6,
    "窗口函数": 10,
    "CTE 与集合": 8,
    "综合案例": 10,
}
TOTAL = 226
DATASET_MIN = {
    "shop": 90, "school": 15, "hr": 15,
    "movie": 8, "hospital": 8, "logistics": 8, "library": 8,
    "bank": 8, "flights": 8, "restaurant": 8, "music": 8, "app": 8,
    "hotel": 4, "ads": 4, "loan": 4,
}


def shape(sql: str) -> str:
    s = re.sub(r"'[^']*'", "?", sql.lower())
    s = re.sub(r"\d+", "?", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> int:
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    exercises = payload["exercises"]
    problems: list[str] = []

    if len(exercises) < TOTAL:
        problems.append(f"题目数应不少于 {TOTAL}，实际 {len(exercises)}")

    ids = [e["id"] for e in exercises]
    if len(set(ids)) != len(ids):
        problems.append("id 有重复")

    dist = Counter(e["topic"] for e in exercises)
    for topic, want in MIN_PER_TOPIC.items():
        if dist.get(topic, 0) < want:
            problems.append(f"分布不足：{topic} 至少 {want}，实际 {dist.get(topic, 0)}")

    per_dataset = Counter(e.get("dataset", "shop") for e in exercises)
    for ds, want in DATASET_MIN.items():
        if per_dataset.get(ds, 0) < want:
            problems.append(f"数据集 {ds} 至少 {want} 题，实际 {per_dataset.get(ds, 0)}")

    shapes = Counter((e.get("dataset", "shop"), shape(e["reference_sql"])) for e in exercises)
    duplicated = [(s, n) for s, n in shapes.items() if n > 1]
    if duplicated:
        problems.append(f"有 {len(duplicated)} 组同结构重复题，例如：{duplicated[0][0][1][:60]}")

    print(f"{'id':10s} {'dataset':8s} {'topic':18s} {'diff':4s} {'rows':5s}  ok")
    for e in exercises:
        eid = e["id"]
        if len(e.get("hints", [])) != 3:
            problems.append(f"{eid}: hints 不是 3 条")
        if e.get("order_matters") and "order by" not in e["reference_sql"].lower():
            problems.append(f"{eid}: 声明了顺序敏感但 SQL 没有 ORDER BY")
        try:
            first = run_sql(e["reference_sql"], e.get("dataset", "shop"))
            second = run_sql(e["reference_sql"], e.get("dataset", "shop"))
        except Exception as exc:  # noqa: BLE001
            problems.append(f"{eid}: 执行失败 -> {exc}")
            print(f"{eid:10s} {'FAILED':18s}")
            continue
        if first["row_count"] == 0:
            problems.append(f"{eid}: 结果为空")
        if not first["columns"]:
            problems.append(f"{eid}: 没有列")
        if first["rows"] != second["rows"]:
            problems.append(f"{eid}: 两次执行结果不一致（不确定）")
        if first["elapsed_ms"] > 3000:
            problems.append(f"{eid}: 超过 3 秒")
        print(
            f"{eid:10s} {e.get('dataset', 'shop'):8s} {e['topic']:18s} "
            f"{e['difficulty']:^4d} {first['row_count']:^5d}  ok"
        )

    # ---- 面试题库 ----
    iv_path = ROOT / "services" / "sql-api" / "data" / "interview.json"
    ivs = json.loads(iv_path.read_text(encoding="utf-8"))["questions"]
    if len(ivs) < 60:
        problems.append(f"面试题应不少于 60 道（且只保留困难题），实际 {len(ivs)}")
    levels = {q.get("difficulty") for q in ivs}
    if min(levels) < 3:
        problems.append(f"面试题应只保留困难题（≥3），实际难度：{sorted(levels)}")
    for q in ivs:
        try:
            r = run_sql(q["reference_sql"], q.get("dataset", "shop"))
        except Exception as exc:  # noqa: BLE001
            problems.append(f"{q['id']}: 面试题执行失败 -> {exc}")
            continue
        if r["row_count"] == 0:
            problems.append(f"{q['id']}: 面试题结果为空")

    print()
    if problems:
        print("FAIL")
        for p in problems:
            print("  -", p)
        return 1
    print(f"PASS {len(exercises)}/{len(exercises)} exercises + {len(ivs)} interview questions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
