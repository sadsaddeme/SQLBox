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
    conn.execute(
        "CREATE TABLE IF NOT EXISTS prefs (user_id TEXT PRIMARY KEY, auto_wrong INTEGER NOT NULL DEFAULT 1, updated_at REAL NOT NULL)"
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

    # Wilson 下界：样本越少，掌握度越保守（做 1 题不会直接 60%）
    z = 1.96
    if attempted:
        phat = accuracy
        denom = 1 + z * z / attempted
        center = phat + z * z / (2 * attempted)
        margin = z * ((phat * (1 - phat) / attempted + z * z / (4 * attempted * attempted)) ** 0.5)
        lower = max(0.0, (center - margin) / denom)
    else:
        lower = 0.0
    score = round(100 * (0.6 * lower + 0.4 * coverage))
    return {
        "mastery": score,
        "accuracy": round(accuracy, 3),
        "coverage": round(coverage, 3),
        "practice_pct": round(100 * coverage, 1),
        "attempted": attempted,
        "solved": solved,
        "total": total,
        "components": {
            "accuracy_lower": round(lower, 3),
            "practice_pct": round(100 * coverage, 1),
        },
        "confidence": "low" if attempted < 10 else "ok",
        "note": "样本较少，先多做几题再看得分" if attempted < 10 else "",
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


def get_prefs(user_id: str) -> dict:
    conn = _conn()
    try:
        row = conn.execute("SELECT auto_wrong FROM prefs WHERE user_id=?", (user_id,)).fetchone()
        return {"auto_wrong": bool(row[0]) if row else True}
    finally:
        conn.close()


def auto_wrong_enabled(user_id: str) -> bool:
    return bool(get_prefs(user_id)["auto_wrong"])


def set_auto_wrong(user_id: str, value: bool) -> dict:
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO prefs (user_id, auto_wrong, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET auto_wrong=excluded.auto_wrong, updated_at=excluded.updated_at",
            (user_id, int(value), time.time()),
        )
        conn.commit()
    finally:
        conn.close()
    return {"auto_wrong": bool(value)}
