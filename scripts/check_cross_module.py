"""跨模块查重：课程示例 / 练习 / 面试，同一数据集下不能出现同结构 SQL。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))
sys.path.insert(0, str(ROOT / "apps" / "web"))

import course_content  # noqa: E402


def shape(sql: str) -> str:
    s = re.sub(r"'[^']*'", "?", sql.lower())
    s = re.sub(r"\d+", "?", s)
    return re.sub(r"\s+", " ", s).strip()


items = []
for sec in course_content.SECTIONS:
    items.append(("course", sec.get("dataset", "shop"), sec["key"], sec["sql"]))
for e in json.loads((ROOT / "services/sql-api/data/exercises.json").read_text(encoding="utf-8"))["exercises"]:
    items.append(("exercise", e.get("dataset", "shop"), e["id"], e["reference_sql"]))
for q in json.loads((ROOT / "services/sql-api/data/interview.json").read_text(encoding="utf-8"))["questions"]:
    items.append(("interview", q.get("dataset", "shop"), q["id"], q["reference_sql"]))

seen: dict[tuple, list] = {}
for kind, ds, ident, sql in items:
    seen.setdefault((ds, shape(sql)), []).append((kind, ident))

dups = {k: v for k, v in seen.items() if len({x[1] for x in v}) > 1}
print("items", len(items), "duplicate groups", len(dups))
for (ds, _), group in list(dups.items())[:10]:
    print(" ", ds, [f"{k}:{i}" for k, i in group])
