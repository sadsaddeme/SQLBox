"""只读 SQL 沙箱：三重防线 + 超时 + 行数上限。

防线：
1) 只读连接（mode=ro）
2) PRAGMA query_only=ON
3) set_authorizer 只放行 SELECT/READ/FUNCTION/RECURSIVE
另外：单语句校验、3 秒超时、100 行上限、字符串长度上限。
"""
from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path

import sqlparse

from datasets import DEFAULT, db_path

DATA_DIR = Path(__file__).resolve().parent / "data"
DB_PATH = DATA_DIR / "sqlbox.db"

SQL_TIMEOUT_S = 3.0
ROW_LIMIT = 100
MAX_SQL_LEN = 4000
MAX_VALUE_BYTES = 1_000_000

_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}


class SandboxError(Exception):
    def __init__(self, type_: str, message: str, hint: str = ""):
        super().__init__(message)
        self.type = type_
        self.message = message
        self.hint = hint


def _authorizer(action, arg1, arg2, dbname, trigger):  # noqa: ANN001
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def _classify(message: str) -> tuple[str, str]:
    m = message.lower()
    if "no such column" in m:
        return "unknown_column", "列名写错了：检查 SELECT / WHERE / ON 里的字段名和表别名。"
    if "no such table" in m:
        return "unknown_table", "表名写错了：可用的表是 users、orders、products、order_items。"
    if "no such function" in m:
        return "unknown_function", "用到了不存在的函数，检查拼写。"
    if "not authorized" in m or "not allowed" in m:
        return "not_select", "只允许 SELECT 查询，不能修改数据或结构。"
    if "string or blob too big" in m:
        return "too_large", "生成的值太大了，换个写法。"
    if "interrupted" in m:
        return "timeout", "查询超过 3 秒，试着先加 WHERE 缩小范围。"
    if "misuse of aggregate" in m:
        return "aggregate", "聚合函数用错了位置，检查 GROUP BY。"
    if "syntax error" in m or "incomplete input" in m or "near " in m:
        return "syntax", "语法错误：看看报错位置附近的关键字和括号。"
    return "runtime", "执行出错，检查 SQL 语法。"


def validate_sql(sql: str) -> str:
    if not sql or not sql.strip():
        raise SandboxError("empty", "SQL 不能为空", "写一句 SELECT 试试。")
    if len(sql) > MAX_SQL_LEN:
        raise SandboxError("too_long", f"SQL 太长了（上限 {MAX_SQL_LEN} 字符）")

    statements = [s for s in sqlparse.split(sql) if s.strip()]
    if len(statements) != 1:
        raise SandboxError("multiple_statements", "一次只能执行一条语句", "把多余的分号去掉。")

    cleaned = sqlparse.format(statements[0], strip_comments=True).strip()
    first = re.match(r"[\(\s]*([A-Za-z_]+)", cleaned)
    if not first or first.group(1).upper() not in {"SELECT", "WITH"}:
        raise SandboxError("not_select", "只允许 SELECT 查询", "这道题不需要改数据。")
    return statements[0].strip().rstrip(";")


def run_sql(sql: str, dataset: str = DEFAULT) -> dict:
    """执行一条只读查询。成功返回结果字典，失败抛 SandboxError。"""
    statement = validate_sql(sql)
    started = time.monotonic()

    conn = sqlite3.connect(f"file:{db_path(dataset)}?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only=ON")
        try:
            conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_VALUE_BYTES)
        except (AttributeError, sqlite3.NotSupportedError):
            pass
        conn.set_authorizer(_authorizer)

        def _progress() -> int:
            return 1 if (time.monotonic() - started) > SQL_TIMEOUT_S else 0

        conn.set_progress_handler(_progress, 2000)

        cursor = conn.execute(statement)
        columns = [d[0] for d in cursor.description] if cursor.description else []
        fetched = cursor.fetchmany(ROW_LIMIT + 1)
        truncated = len(fetched) > ROW_LIMIT
        rows = [list(r) for r in fetched[:ROW_LIMIT]]
        return {
            "ok": True,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "truncated": truncated,
            "elapsed_ms": int((time.monotonic() - started) * 1000),
            "error": None,
        }
    except sqlite3.OperationalError as exc:
        type_, hint = _classify(str(exc))
        raise SandboxError(type_, str(exc), hint) from exc
    except sqlite3.Error as exc:
        raise SandboxError("runtime", str(exc)) from exc
    finally:
        conn.close()


def explain(sql: str, dataset: str = DEFAULT) -> list[str] | None:
    """执行计划（只用于效率评分）。失败返回 None。"""
    try:
        statement = validate_sql(sql)
        conn = sqlite3.connect(f"file:{db_path(dataset)}?mode=ro", uri=True)
        try:
            conn.execute("PRAGMA query_only=ON")
            rows = conn.execute(f"EXPLAIN QUERY PLAN {statement}").fetchall()
            return [str(r[-1]) for r in rows]
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return None


def schema_summary(dataset: str = DEFAULT) -> str:
    """给前端与提示词用的表结构文本。"""
    conn = sqlite3.connect(f"file:{db_path(dataset)}?mode=ro", uri=True)
    try:
        lines: list[str] = []
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        for table in tables:
            cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
            rendered = ", ".join(f"{c[1]} {c[2]}" for c in cols)
            lines.append(f"{table}({rendered})")
        return "\n".join(lines)
    finally:
        conn.close()
