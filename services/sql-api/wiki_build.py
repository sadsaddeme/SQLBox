"""构建 Wiki 知识卡 + FTS5 索引。

卡片来源：
- 课程 37 节 → 概念卡（复用已有的课程正文）
- 15 套数据集 → 数据集卡（schema + 口径）
- 6 类沙箱错误 → 错误卡
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))
sys.path.insert(0, str(ROOT / "apps" / "web"))

import datasets  # noqa: E402
import sandbox  # noqa: E402

WIKI = ROOT / "wiki"
CARDS = WIKI / "cards.json"
DB = WIKI / "wiki.db"

ERROR_CARDS = [
    ("err_syntax", "语法错误：near ... syntax error", "检查 SELECT/FROM/WHERE 顺序、逗号、括号是否成对。"),
    ("err_column", "未知列：no such column", "核对表里的真实列名；多表连接时加别名，如 u.name。"),
    ("err_table", "未知表：no such table", "确认数据集和表名；课程页每节都标了用哪套库。"),
    ("err_timeout", "查询超时", "减少笛卡尔积、先过滤再连接、避免 SELECT * 大表全扫。"),
    ("err_multi", "只允许一条语句", "去掉分号后的第二条语句；提交前只保留一个 SELECT。"),
    ("err_permission", "只允许只读查询", "沙箱只允许 SELECT；不要用 INSERT/UPDATE/DELETE/DDL。"),
]


def _clip(text: str, limit: int = 700) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    return text if len(text) <= limit else text[:limit] + "…"


def _concept_cards() -> list[dict]:
    import course_content

    cards = []
    for section in course_content.SECTIONS:
        key = section["key"]
        cards.append({
            "id": key,
            "type": "concept",
            "title": section["title"],
            "topic": section["title"].split("·")[-1].strip(),
            "dataset": section.get("dataset", "shop"),
            "body": _clip(f"{section.get('summary', '')}\n\n{section.get('body', '')}"),
        })
    return cards


def _dataset_cards() -> list[dict]:
    cards = []
    for key in datasets.DATASETS:
        label = datasets.label(key)
        try:
            schema = sandbox.schema_summary(key)
        except Exception:  # noqa: BLE001
            schema = ""
        tables = "、".join(datasets.tables(key))
        cards.append({
            "id": f"ds_{key}",
            "type": "dataset",
            "title": f"数据集：{label}（{key}）",
            "topic": "数据口径",
            "dataset": key,
            "body": _clip(f"表：{tables}\n{schema}"),
        })
    return cards


def _error_cards() -> list[dict]:
    return [
        {
            "id": cid,
            "type": "error",
            "title": title,
            "topic": "错误处理",
            "dataset": "",
            "body": body,
        }
        for cid, title, body in ERROR_CARDS
    ]


def build() -> dict:
    WIKI.mkdir(parents=True, exist_ok=True)
    cards = _concept_cards() + _dataset_cards() + _error_cards()
    CARDS.write_text(json.dumps({"cards": cards}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    try:
        try:
            conn.execute("CREATE VIRTUAL TABLE cards_fts USING fts5(id UNINDEXED, title, topic, dataset, body, tokenize='trigram')")
        except sqlite3.OperationalError:
            conn.execute("CREATE VIRTUAL TABLE cards_fts USING fts5(id UNINDEXED, title, topic, dataset, body)")
        conn.executemany(
            "INSERT INTO cards_fts (id, title, topic, dataset, body) VALUES (?,?,?,?,?)",
            [(c["id"], c["title"], c["topic"], c["dataset"], c["body"]) for c in cards],
        )
        conn.commit()
    finally:
        conn.close()
    return {"cards": len(cards), "db": str(DB)}


if __name__ == "__main__":
    print(build())
