"""扫描题库/面试/课程里的 SQLite 专有写法，输出方言清单。

用法：python scripts/check_dialect.py
退出码：0（只报告，不阻断）。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "web"))

import course_content  # noqa: E402

PATTERNS = {
    "julianday": re.compile(r"julianday", re.I),
    "strftime": re.compile(r"strftime", re.I),
    "iif": re.compile(r"\biif\s*\(", re.I),
    "concat_op": re.compile(r"\|\|"),
    "limit_offset": re.compile(r"LIMIT\s+\d+\s+OFFSET", re.I),
}

items: list[tuple[str, str, str]] = []
for ex in json.loads((ROOT / "services/sql-api/data/exercises.json").read_text(encoding="utf-8"))["exercises"]:
    items.append(("exercise", ex["id"], ex["reference_sql"]))
for q in json.loads((ROOT / "services/sql-api/data/interview.json").read_text(encoding="utf-8"))["questions"]:
    items.append(("interview", q["id"], q["reference_sql"]))
for sec in course_content.SECTIONS:
    items.append(("course", sec["key"], sec["sql"]))

hits: dict[str, list[str]] = {k: [] for k in PATTERNS}
for kind, ident, sql in items:
    for name, pat in PATTERNS.items():
        if pat.search(sql):
            hits[name].append(f"{kind}:{ident}")

print(f"共扫描 {len(items)} 条 SQL（练习/面试/课程）")
for name, ids in hits.items():
    print(f"- {name}: {len(ids)} 条" + (f"  例：{', '.join(ids[:5])}" if ids else ""))

mysql_ready = sum(
    1
    for ex in json.loads((ROOT / "services/sql-api/data/exercises.json").read_text(encoding="utf-8"))["exercises"]
    if ex.get("mysql_sql")
)
print(f"- 已提供 MySQL 对照的练习：{mysql_ready} 条")
