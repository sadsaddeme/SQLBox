"""从 schema.sql + seed.sql 构建只读用的 sqlbox.db。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "services" / "sql-api" / "data"
DB = DATA / "sqlbox.db"


def build() -> None:
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    try:
        conn.executescript((DATA / "schema.sql").read_text(encoding="utf-8"))
        conn.executescript((DATA / "seed.sql").read_text(encoding="utf-8"))
        conn.commit()
        for table in ("users", "orders", "products", "order_items"):
            n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"{table:12s} {n:4d} rows")
    finally:
        conn.close()
    print(f"db -> {DB}  ({DB.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    try:
        build()
    except Exception as exc:  # noqa: BLE001
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        raise
