"""用户态：收藏（带理由）、错题。"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "state.db"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS favorites (user_id TEXT, exercise_id TEXT, note TEXT NOT NULL DEFAULT '', created_at REAL NOT NULL, PRIMARY KEY (user_id, exercise_id))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS wrong (user_id TEXT, exercise_id TEXT, sql TEXT NOT NULL, times INTEGER NOT NULL DEFAULT 1, updated_at REAL NOT NULL, PRIMARY KEY (user_id, exercise_id))"
    )
    cols = {row[1] for row in conn.execute("PRAGMA table_info(favorites)")}
    if "note" not in cols:
        conn.execute("ALTER TABLE favorites ADD COLUMN note TEXT NOT NULL DEFAULT ''")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS progress (user_id TEXT, exercise_id TEXT, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 1, updated_at REAL NOT NULL, PRIMARY KEY (user_id, exercise_id))"
    )
    return conn


def record_attempt(user_id: str, exercise_id: str, ok: bool) -> None:
    conn = _conn()
    try:
        conn.execute(
            """
            INSERT INTO progress (user_id, exercise_id, status, attempts, updated_at)
            VALUES (?, ?, ?, 1, ?)
            ON CONFLICT(user_id, exercise_id)
            DO UPDATE SET status=excluded.status, attempts=progress.attempts + 1, updated_at=excluded.updated_at
            """,
            (user_id, exercise_id, "solved" if ok else "tried", time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def mastery(user_id: str, total: int) -> dict:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT status, attempts FROM progress WHERE user_id=?", (user_id,)
        ).fetchall()
    finally:
        conn.close()
    attempted = len(rows)
    solved = sum(1 for status, _ in rows if status == "solved")
    accuracy = solved / attempted if attempted else 0.0
    coverage = min(1.0, attempted / total) if total else 0.0
    score = round(100 * (0.6 * accuracy + 0.4 * coverage))
    return {
        "mastery": score,
        "accuracy": round(accuracy, 3),
        "coverage": round(coverage, 3),
        "attempted": attempted,
        "solved": solved,
        "total": total,
    }


def toggle_favorite(user_id: str, exercise_id: str, note: str = "") -> bool:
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
            "INSERT INTO favorites (user_id, exercise_id, note, created_at) VALUES (?, ?, ?, ?)",
            (user_id, exercise_id, note, time.time()),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def set_note(user_id: str, exercise_id: str, note: str) -> None:
    conn = _conn()
    try:
        conn.execute(
            "UPDATE favorites SET note=? WHERE user_id=? AND exercise_id=?", (note, user_id, exercise_id)
        )
        conn.commit()
    finally:
        conn.close()


def list_favorites(user_id: str) -> list[str]:
    conn = _conn()
    try:
        return [
            r[0]
            for r in conn.execute(
                "SELECT exercise_id FROM favorites WHERE user_id=? ORDER BY created_at DESC", (user_id,)
            ).fetchall()
        ]
    finally:
        conn.close()


def favorite_items(user_id: str) -> list[dict]:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT exercise_id, note, created_at FROM favorites WHERE user_id=? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [{"exercise_id": r[0], "note": r[1] or "", "created_at": r[2]} for r in rows]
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
            "SELECT exercise_id, times, updated_at FROM wrong WHERE user_id=? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
        return [{"exercise_id": r[0], "times": r[1], "updated_at": r[2]} for r in rows]
    finally:
        conn.close()
