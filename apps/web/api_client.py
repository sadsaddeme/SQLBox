"""后端 API 的薄客户端：统一超时与错误提示。"""
from __future__ import annotations

import os
from pathlib import Path


def _load_env() -> None:
    """让 Streamlit 进程也能读到根目录 .env（API Key 等）。"""
    env = Path(__file__).resolve().parents[2] / ".env"
    if not env.exists():
        return
    for raw in env.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _load_secrets() -> None:
    """Streamlit Cloud 用 Secrets 注入，本地用 .env；两者都转成环境变量。"""
    try:
        import streamlit as st

        for key in ("SQL_API_URL", "SQLBOX_API_KEY"):
            if key in os.environ:
                continue
            try:
                value = st.secrets[key]
            except Exception:  # noqa: BLE001
                continue
            os.environ[key] = str(value)
    except Exception:  # noqa: BLE001
        pass


_load_env()
_load_secrets()

import requests  # noqa: E402

BASE = os.getenv("SQL_API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 60


class ApiError(RuntimeError):
    pass


def _headers() -> dict:
    key = os.getenv("SQLBOX_API_KEY", "").strip()
    return {"X-API-Key": key} if key else {}


def _request(method: str, path: str, payload: dict | None = None) -> dict:
    url = f"{BASE}{path}"
    try:
        if method == "GET":
            resp = requests.get(url, timeout=TIMEOUT, headers=_headers())
        else:
            resp = requests.post(url, json=payload or {}, timeout=TIMEOUT, headers=_headers())
        if resp.status_code >= 400:
            detail = ""
            try:
                body = resp.json()
                detail = str(body.get("detail") or body)[:300]
            except Exception:  # noqa: BLE001
                detail = resp.text[:300]
            raise ApiError(f"后端返回 {resp.status_code}：{detail}")
        return resp.json()
    except requests.RequestException as exc:
        raise ApiError(
            f"无法连接后端（{BASE}）。\n"
            "本地：请先运行 scripts/dev.ps1。\n"
            "云端：确认 API 服务已启动；Render 免费层休眠后冷启动约 30–60 秒，刷新重试。"
            f"\n{exc}"
        ) from exc


def get(path: str) -> dict:
    return _request("GET", path)


def post(path: str, payload: dict | None = None) -> dict:
    return _request("POST", path, payload)


def health() -> dict:
    return get("/api/health")


def schema() -> dict:
    return get("/api/schema")


def preview(limit: int = 5, dataset: str = "shop") -> dict:
    return get(f"/api/preview?limit={limit}&dataset={dataset}")


def exercises() -> dict:
    return get("/api/exercises")


def exercise(exercise_id: str) -> dict:
    return get(f"/api/exercises/{exercise_id}")


def solution(exercise_id: str) -> dict:
    return get(f"/api/exercises/{exercise_id}/solution")


def run_sql(sql: str, dataset: str = "shop") -> dict:
    return post("/api/run_sql", {"sql": sql, "dataset": dataset})


def agent_start(session_id: str, exercise_id: str) -> dict:
    return post("/api/agent/start", {"session_id": session_id, "exercise_id": exercise_id})


def agent_submit(session_id: str, sql: str, user_id: str | None = None) -> dict:
    payload: dict = {"session_id": session_id, "sql": sql}
    if user_id:
        payload["user_id"] = user_id
    return post("/api/agent/submit", payload)


def agent_hint(session_id: str) -> dict:
    return post("/api/agent/hint", {"session_id": session_id})


def agent_chat(session_id: str, message: str, context: str | None = None) -> dict:
    payload: dict = {"session_id": session_id, "message": message}
    if context:
        payload["context"] = context
    return post("/api/agent/chat", payload)


def agent_trace(goal: str, exercise_id: str, sql: str | None = None, dataset: str = "shop") -> dict:
    payload: dict = {"goal": goal, "exercise_id": exercise_id, "dataset": dataset}
    if sql:
        payload["sql"] = sql
    return post("/api/agent/trace", payload)


def favorite_toggle(user_id: str, exercise_id: str, note: str = "") -> dict:
    return post("/api/user/favorite", {"user_id": user_id, "exercise_id": exercise_id, "note": note})


def favorite_items(user_id: str) -> list[dict]:
    return get(f"/api/user/favorites?user_id={user_id}")["items"]


def set_note(user_id: str, exercise_id: str, note: str) -> dict:
    return post("/api/user/note", {"user_id": user_id, "exercise_id": exercise_id, "note": note})


def weakness_generate(user_id: str) -> dict:
    return post("/api/weakness/generate", {"user_id": user_id})


def plan_chat(user_id: str, message: str) -> dict:
    return post("/api/plan/chat", {"user_id": user_id, "message": message})


def favorites(user_id: str) -> list[str]:
    return [item["exercise_id"] for item in get(f"/api/user/favorites?user_id={user_id}")["items"]]


def wrong_list(user_id: str) -> list[dict]:
    return get(f"/api/user/wrong?user_id={user_id}")["items"]


def wrong_clear(user_id: str, exercise_id: str) -> dict:
    return post("/api/user/wrong/clear", {"user_id": user_id, "exercise_id": exercise_id})


def mastery(user_id: str) -> dict:
    return get(f"/api/user/mastery?user_id={user_id}")


def prefs(user_id: str) -> dict:
    return get(f"/api/user/prefs?user_id={user_id}")


def set_prefs(user_id: str, auto_wrong: bool) -> dict:
    return post("/api/user/prefs", {"user_id": user_id, "auto_wrong": auto_wrong})


def interview_start(exercise_id: str | None = None) -> dict:
    return post("/api/interview/start", {"exercise_id": exercise_id})


def interview_generate(user_id: str | None = None) -> dict:
    payload = {"user_id": user_id} if user_id else {}
    return post("/api/interview/generate", payload)


def interview_round_start() -> dict:
    return post("/api/interview/round/start", {})


def interview_round_submit(answers: list[dict], user_id: str | None = None) -> dict:
    payload: dict = {"answers": answers}
    if user_id:
        payload["user_id"] = user_id
    return post("/api/interview/round/submit", payload)


def interview_review(reports: list[dict]) -> dict:
    return post("/api/interview/review", {"reports": reports})


def interview_submit(exercise_id: str, sql: str, elapsed_s: float, user_id: str | None = None) -> dict:
    payload = {"exercise_id": exercise_id, "sql": sql, "elapsed_s": elapsed_s}
    if user_id:
        payload["user_id"] = user_id
    return post("/api/interview/submit", payload)


def weakness_submit(user_id: str, question_id: str, sql: str, elapsed_s: float = 0.0) -> dict:
    return post(
        "/api/weakness/submit",
        {"user_id": user_id, "question_id": question_id, "sql": sql, "elapsed_s": elapsed_s},
    )


def weakness_solution(user_id: str, question_id: str) -> dict:
    return post("/api/weakness/solution", {"user_id": user_id, "question_id": question_id})


def weakness_list(user_id: str) -> list[dict]:
    return get(f"/api/weakness/list?user_id={user_id}")["items"]


def weakness_report(user_id: str, question_id: str, reason: str = "") -> dict:
    return post(
        "/api/weakness/report",
        {"user_id": user_id, "question_id": question_id, "reason": reason},
    )
