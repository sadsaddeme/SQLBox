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
    {
        "id": "err_syntax",
        "title": "语法错误：near ... syntax error",
        "symptom": "执行直接报 near \"...\" syntax error 或 incomplete input。",
        "cause": "关键字顺序错、逗号/括号/引号不配对。",
        "fix": "按 SELECT → FROM → WHERE 顺序检查；括号成对，字符串用单引号。",
    },
    {
        "id": "err_column",
        "title": "未知列：no such column",
        "symptom": "报错 no such column: xxx。",
        "cause": "列名拼错，或用了别的表的列却没 JOIN。",
        "fix": "对照 schema 核对列名；多表连接时加别名，如 u.name。",
    },
    {
        "id": "err_table",
        "title": "未知表：no such table",
        "symptom": "报错 no such table: xxx。",
        "cause": "表名拼错，或用了别的数据集的表。",
        "fix": "对照数据集卡确认表名；课程每节都标了用哪套库。",
    },
    {
        "id": "err_function",
        "title": "未知函数：no such function",
        "symptom": "报错 no such function: XXX。",
        "cause": "用了别的数据库的函数（如 MySQL 的 DATE_FORMAT）。",
        "fix": "改用 SQLite 的函数：strftime、iif、COALESCE。",
    },
    {
        "id": "err_permission",
        "title": "只允许只读查询",
        "symptom": "报错 not authorized 或只允许 SELECT。",
        "cause": "写了 INSERT/UPDATE/DELETE/CREATE 等写操作。",
        "fix": "沙箱只允许 SELECT；把写操作改成查询。",
    },
    {
        "id": "err_timeout",
        "title": "查询超时",
        "symptom": "3 秒内没跑完，报 interrupted。",
        "cause": "笛卡尔积、全表扫描、缺连接条件。",
        "fix": "先 WHERE 缩小范围，再 JOIN；避免无 ON 的连接。",
    },
    {
        "id": "err_aggregate",
        "title": "聚合函数位置错：misuse of aggregate",
        "symptom": "报错 misuse of aggregate: COUNT()。",
        "cause": "把聚合写进 WHERE，或 SELECT 里混了非分组列。",
        "fix": "过滤聚合结果用 HAVING；非聚合列要么分组，要么去掉。",
    },
    {
        "id": "err_multi",
        "title": "只允许一条语句",
        "symptom": "提示一次只能执行一条语句。",
        "cause": "分号后还有第二条 SQL。",
        "fix": "删掉多余语句，提交前只保留一个 SELECT。",
    },
    {
        "id": "err_too_large",
        "title": "结果太大：string or blob too big",
        "symptom": "报错 string or blob too big。",
        "cause": "生成了超长字符串（如 repeat/randomblob）。",
        "fix": "换写法，别生成超大字段。",
    },
    {
        "id": "err_too_long",
        "title": "SQL 太长",
        "symptom": "提示 SQL 超过长度上限。",
        "cause": "一次性写了过长 SQL 或粘贴了多余内容。",
        "fix": "拆成 CTE 分步写，或删掉无关内容。",
    },
    {
        "id": "err_empty",
        "title": "空 SQL",
        "symptom": "提示 SQL 不能为空。",
        "cause": "没写内容就提交。",
        "fix": "先写一句 SELECT。",
    },
    {
        "id": "err_runtime",
        "title": "运行时错误",
        "symptom": "报错但不是语法/列名问题。",
        "cause": "类型不匹配、除零、日期格式不对等。",
        "fix": "逐段执行定位；检查类型与日期格式。",
    },
]

ERROR_CARD_BY_TYPE = {
    "syntax": "err_syntax",
    "unknown_column": "err_column",
    "unknown_table": "err_table",
    "unknown_function": "err_function",
    "not_select": "err_permission",
    "timeout": "err_timeout",
    "aggregate": "err_aggregate",
    "multiple_statements": "err_multi",
    "too_large": "err_too_large",
    "too_long": "err_too_long",
    "empty": "err_empty",
    "runtime": "err_runtime",
}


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
            "id": card["id"],
            "type": "error",
            "title": card["title"],
            "topic": "错误处理",
            "dataset": "",
            "body": (
                f"现象：{card['symptom']}\n"
                f"原因：{card['cause']}\n"
                f"修法：{card['fix']}"
            ),
        }
        for card in ERROR_CARDS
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
