"""生成 MySQL 建表参考（只做参考，不在本项目执行）。

用法：python scripts/build_mysql_schema.py
输出：data/mysql_schema/<dataset>.sql
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

import datasets  # noqa: E402

OUT = ROOT / "data" / "mysql_schema"
DATE_HINTS = ("date", "day", "check_in", "check_out", "due", "repay", "birth")
DATETIME_HINTS = ("_at", "time")


def mysql_type(name: str, sqlite_type: str) -> str:
    base = (sqlite_type or "").upper()
    low = name.lower()
    if any(h in low for h in DATETIME_HINTS) and "date" not in low:
        return "DATETIME"
    if any(h in low for h in DATE_HINTS):
        return "DATE"
    if "INT" in base:
        return "INT"
    if any(t in base for t in ("REAL", "FLOAT", "DOUBLE", "NUMERIC", "DECIMAL")):
        return "DECIMAL(10,2)"
    return "VARCHAR(255)"


def build(dataset: str) -> str:
    lines = [f"-- {dataset}: MySQL 8 参考建表（由 SQLite schema 自动生成，未执行）", "SET NAMES utf8mb4;", ""]
    conn = sqlite3.connect(f"file:{datasets.db_path(dataset)}?mode=ro", uri=True)
    try:
        for table in datasets.tables(dataset):
            cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
            body = []
            for _, name, col_type, notnull, default, pk in cols:
                col = f"  `{name}` {mysql_type(name, col_type)}"
                if pk:
                    col += " NOT NULL AUTO_INCREMENT"
                elif notnull:
                    col += " NOT NULL"
                if default is not None:
                    col += f" DEFAULT {default}"
                body.append(col)
            pk_cols = [c[1] for c in cols if c[5]]
            if pk_cols and len(pk_cols) == 1:
                body.append(f"  PRIMARY KEY (`{pk_cols[0]}`)")
            lines.append(f"CREATE TABLE `{table}` (")
            lines.append(",\n".join(body))
            lines.append(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")
            lines.append("")
    finally:
        conn.close()
    return "\n".join(lines)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for key in datasets.DATASETS:
        path = OUT / f"{key}.sql"
        path.write_text(build(key), encoding="utf-8")
        print("wrote", path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
