"""用户态存储：收藏夹、错题集。

用独立可写库 state.db（教学库仍是只读，两者不混）。
user_id 目前来自浏览器 URL 的 ?uid=，换浏览器就是另一个人；
将来接账号体系时把它换成真实用户 id 即可。
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "state.db"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS favorites (
            user_id TEXT NOT NULL,
            exercise_id TEXT NOT NULL,
            created_at REAL NOT NULL,
            PRIMARY KEY (user_id, exercise_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS wrong (
            user_id TEXT NOT NULL,
            exercise_id TEXT NOT NULL,
            sql TEXT NOT NULL,
            times INTEGER NOT NULL DEFAULT 1,
            updated_at REAL NOT NULL,
            PRIMARY KEY (user_id, exercise_id)
        )
        """
    )
    return conn


def toggle_favorite(user_id: str, exercise_id: str) -> bool:
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT 1 FROM favorites WHERE user_id=? AND exercise_id=?", (user_id, exercise_id)
        ).fetchone()
        if row:
            conn.execute("DELETE FROM favorites WHERE user_id=? AND exercise_id=?", (user_id, exercise_id))
            conn.commit()
            return False
        conn.execute(
            "INSERT INTO favorites (user_id, exercise_id, created_at) VALUES (?, ?, ?)",
            (user_id, exercise_id, time.time()),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def list_favorites(user_id: str) -> list[str]:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT exercise_id FROM favorites WHERE user_id=? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def record_wrong(user_id: str, exercise_id: str, sql: str) -> None:
    conn = _conn()
    try:
        conn.execute(
            """
            INSERT INTO wrong (user_id, exercise_id, sql, times, updated_at)
            VALUES (?, ?, ?, 1, ?)
            ON CONFLICT(user_id, exercise_id)
            DO UPDATE SET sql=excluded.sql, times=wrong.times + 1, updated_at=excluded.updated_at
            """,
            (user_id, exercise_id, sql, time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def clear_wrong(user_id: str, exercise_id: str) -> None:
    conn = _conn()
    try:
        conn.execute("DELETE FROM wrong WHERE user_id=? AND exercise_id=?", (user_id, exercise_id))
        conn.commit()
    finally:
        conn.close()


def list_wrong(user_id: str) -> list[dict]:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT exercise_id, times, updated_at FROM wrong WHERE user_id=? ORDER BY updated_at DESC", (user_id,)
        ).fetchall()
        return [{"exercise_id": r[0], "times": r[1], "updated_at": r[2]} for r in rows]
    finally:
        conn.close()
