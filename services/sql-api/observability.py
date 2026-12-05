"""可观测数据落库：请求日志 + agent 运行摘要（SQLite）。

写入失败绝不影响请求；查询只做聚合。
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

DB = Path(__file__).resolve().parent / "data" / "observability.db"
RETENTION_S = 7 * 86400


def _conn() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=5)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS requests ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, request_id TEXT, method TEXT, "
        "path TEXT, status INTEGER, ms INTEGER, ip TEXT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS runs ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, planner TEXT, steps INTEGER, "
        "stop_reason TEXT, elapsed_ms INTEGER, goal_len INTEGER, ok INTEGER)"
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_ts ON requests(ts)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_runs_ts ON runs(ts)")
    return conn


def record_request(request_id: str, method: str, path: str, status: int, ms: int, ip: str) -> None:
    try:
        conn = _conn()
        try:
            conn.execute(
                "INSERT INTO requests (ts, request_id, method, path, status, ms, ip) VALUES (?,?,?,?,?,?,?)",
                (time.time(), request_id, method, path, status, ms, ip),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        pass


def record_run(planner: str, steps: int, stop_reason: str, elapsed_ms: int, goal_len: int, ok: bool) -> None:
    try:
        conn = _conn()
        try:
            conn.execute(
                "INSERT INTO runs (ts, planner, steps, stop_reason, elapsed_ms, goal_len, ok) "
                "VALUES (?,?,?,?,?,?,?)",
                (time.time(), planner, steps, stop_reason, elapsed_ms, goal_len, int(ok)),
            )
            conn.execute("DELETE FROM requests WHERE ts < ?", (time.time() - RETENTION_S,))
            conn.execute("DELETE FROM runs WHERE ts < ?", (time.time() - RETENTION_S,))
            conn.commit()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        pass


def summary() -> dict:
    try:
        conn = _conn()
        try:
            day = time.strftime("%Y-%m-%d")
            start = time.mktime(time.strptime(day, "%Y-%m-%d"))
            row = conn.execute(
                "SELECT COUNT(*), AVG(ms), SUM(CASE WHEN status >= 400 THEN 1 ELSE 0 END) "
                "FROM requests WHERE ts >= ?",
                (start,),
            ).fetchone()
            runs = conn.execute(
                "SELECT COUNT(*), AVG(elapsed_ms) FROM runs WHERE ts >= ?", (start,)
            ).fetchone()
            stops = dict(
                conn.execute(
                    "SELECT stop_reason, COUNT(*) FROM runs WHERE ts >= ? GROUP BY stop_reason", (start,)
                ).fetchall()
            )
            return {
                "requests_today": row[0] or 0,
                "avg_ms": int(row[1] or 0),
                "errors_today": row[2] or 0,
                "runs_today": runs[0] or 0,
                "run_avg_ms": int(runs[1] or 0),
                "stop_reasons": stops,
            }
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return {"requests_today": 0, "avg_ms": 0, "errors_today": 0, "runs_today": 0,
                "run_avg_ms": 0, "stop_reasons": {}}
