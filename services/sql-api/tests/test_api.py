"""API 与沙箱的回归测试：pytest -q"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "services" / "sql-api"))

import main  # noqa: E402

client = TestClient(main.app)

RIGHT_JOIN_01 = (
    "SELECT u.name, SUM(o.amount) AS total FROM users u "
    "JOIN orders o ON o.user_id = u.id GROUP BY u.id, u.name "
    "ORDER BY total DESC, u.id ASC"
)


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["exercises"] >= 100
    assert data["interview"] >= 60


def test_agent_config_and_workflow():
    cfg = client.get("/api/agent/config").json()
    assert cfg["ok"] is True
    assert cfg["config"]["version"] == 2
    assert "temperature" in cfg["config"]
    assert "max_steps" in cfg["config"]["limits"]

    bad = client.put("/api/agent/config", json={"routing": {"planner": "nope"}})
    assert bad.status_code == 400

    good = client.put("/api/agent/config", json={"limits": {"max_steps": 6}})
    assert good.status_code == 200
    assert good.json()["config"]["limits"]["max_steps"] == 6
    client.put("/api/agent/config", json={"limits": {"max_steps": 5}})

    flow = client.get("/api/agent/workflow").json()["workflow"]
    ids = {s["id"] for s in flow["states"]}
    assert {"start", "execute", "compare", "hint"} <= ids
    assert any(t["from"] == "compare" and t["to"] == "pass" for t in flow["transitions"])


def test_agent_trace_metrics(monkeypatch):
    monkeypatch.setenv("AGENT_PLANNER", "rule")
    body = {
        "goal": "帮我看看",
        "exercise_id": "join_03",
        "sql": "SELECT 1",
    }
    data = client.post("/api/agent/trace", json=body).json()
    assert data["ok"] is True
    assert data["steps"] >= 1
    assert data["stop_reason"] in {"final", "max_steps", "no_action"}
    assert all("ms" in step for step in data["trace"])


def test_weakness_private_flow():
    gen = client.post("/api/weakness/generate", json={"user_id": "weak-a"}).json()
    assert gen["ok"] is True
    qid = gen["id"]

    report = client.post(
        "/api/weakness/submit",
        json={"user_id": "weak-a", "question_id": qid, "sql": "SELECT 1"},
    ).json()
    assert "reference_sql" not in report
    assert report["score"] < 60
    assert set(report["breakdown"]) == {"correctness", "efficiency", "expression", "edge"}

    other = client.post(
        "/api/weakness/submit",
        json={"user_id": "weak-b", "question_id": qid, "sql": "SELECT 1"},
    )
    assert other.status_code == 403

    solution = client.post(
        "/api/weakness/solution",
        json={"user_id": "weak-a", "question_id": qid},
    ).json()
    assert solution["sql"]


def test_interview_generate_is_disabled():
    data = client.post("/api/interview/generate", json={}).json()
    assert data["ok"] is False
    assert data["error"]["type"] == "moved"


def test_wiki_search_and_stats():
    data = client.get("/api/wiki/search", params={"q": "LEFT JOIN", "k": 3}).json()
    assert data["ok"] is True
    assert data["hits"]
    assert "s10" in [h["id"] for h in data["hits"][:3]]

    stats = client.get("/api/wiki/stats").json()
    assert stats["cards"] >= 60


def test_wiki_error_mapping():
    from wiki_agent import card_for_error

    assert card_for_error("unknown_column") == "err_column"
    assert card_for_error("not_select") == "err_permission"
    assert card_for_error("timeout") == "err_timeout"


def test_observability_summary():
    client.post(
        "/api/agent/trace",
        json={"goal": "看看", "exercise_id": "join_03", "sql": "SELECT 1"},
    )
    summary = client.get("/api/observability/summary").json()
    assert summary["requests_today"] >= 1
    assert summary["runs_today"] >= 1
    assert "stop_reasons" in summary


def test_unhandled_error_returns_json(monkeypatch):
    from fastapi.testclient import TestClient

    import main

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(main.agent_core, "run", boom)
    safe = TestClient(main.app, raise_server_exceptions=False)
    resp = safe.post(
        "/api/agent/trace",
        json={"goal": "x", "exercise_id": "join_03", "sql": "SELECT 1"},
    )
    assert resp.status_code == 500
    assert resp.json()["detail"] == "internal error"
    assert resp.headers.get("X-Request-ID")


def test_cors_origins_from_env(monkeypatch):
    import security

    monkeypatch.setenv("SQLBOX_CORS_ORIGINS", "https://a.example, https://b.example")
    assert security.origins() == ["https://a.example", "https://b.example"]


def test_api_key_and_rate_limit(monkeypatch):
    import security

    security.reset()
    monkeypatch.setenv("SQLBOX_API_KEY", "secret")
    assert client.get("/api/exercises").status_code == 401
    assert client.get("/api/exercises", headers={"X-API-Key": "secret"}).status_code == 200

    monkeypatch.setenv("SQLBOX_API_KEY", "")
    monkeypatch.setenv("SQLBOX_RATE_LIMIT", "2")
    security.reset()
    assert client.get("/api/wiki/stats").status_code == 200
    assert client.get("/api/wiki/stats").status_code == 200
    assert client.get("/api/wiki/stats").status_code == 429
    security.reset()


def test_mastery_is_conservative_on_small_sample():
    user = "mastery-new"
    client.post("/api/agent/start", json={"session_id": "m1", "exercise_id": "select_01"})
    result = client.post(
        "/api/agent/submit",
        json={"session_id": "m1", "sql": "SELECT name, city FROM users;", "user_id": user},
    ).json()
    assert result["match"] is True

    mastery = client.get("/api/user/mastery", params={"user_id": user}).json()
    assert mastery["attempted"] == 1
    assert mastery["mastery"] < 30
    assert mastery["practice_pct"] > 0
    assert mastery["note"]


def test_wrong_items_have_topic_and_question():
    user = "wrong-meta"
    client.post("/api/agent/start", json={"session_id": "w1", "exercise_id": "join_03"})
    client.post("/api/agent/submit", json={"session_id": "w1", "sql": "SELECT 1", "user_id": user})

    items = client.get("/api/user/wrong", params={"user_id": user}).json()["items"]
    assert items
    assert items[0]["topic"]
    assert items[0]["question"]
    assert items[0]["available"] is True
    assert items[0]["source"] == "practice"


def test_auto_wrong_preference():
    user = "auto-wrong-test"
    client.post("/api/user/prefs", json={"user_id": user, "auto_wrong": False})
    client.post("/api/agent/start", json={"session_id": "aw1", "exercise_id": "select_01"})
    result = client.post(
        "/api/agent/submit",
        json={"session_id": "aw1", "sql": "SELECT 1", "user_id": user},
    ).json()
    assert result["wrong_saved"] is False
    assert client.get("/api/user/wrong", params={"user_id": user}).json()["items"] == []
    client.post("/api/user/prefs", json={"user_id": user, "auto_wrong": True})


def test_interview_wrong_is_enriched():
    import interview

    user = "iv-wrong-test"
    qid = interview.pool()[0]
    client.post(
        "/api/interview/submit",
        json={"exercise_id": qid, "sql": "SELECT 1", "elapsed_s": 1, "user_id": user},
    )
    items = client.get("/api/user/wrong", params={"user_id": user}).json()["items"]
    iv = [i for i in items if i["exercise_id"].startswith("iv_")]
    assert iv
    assert iv[0]["available"] is True
    assert iv[0]["source"] == "interview"
    assert iv[0]["topic"]


def test_interview_error_report_has_topic_and_note():
    import interview

    qid = interview.pool()[0]
    report = client.post(
        "/api/interview/submit",
        json={"exercise_id": qid, "sql": "1"},
    ).json()
    assert report["topic"]
    assert report["error"]["type"]
    assert report["notes"]["correctness"]


def test_plan_chat_offtopic_guard():
    off = client.post(
        "/api/plan/chat",
        json={"user_id": "plan-guard", "message": "我想学吉他，怎么开始"},
    ).json()["reply"]
    assert "只负责 SQL" in off
    assert "买一把" not in off

    ok = client.post(
        "/api/plan/chat",
        json={"user_id": "plan-guard", "message": "给我一个学习计划"},
    ).json()["reply"]
    assert ("SQL" in ok) or ("错题" in ok) or ("练习" in ok)


def test_weakness_list():
    gen = client.post("/api/weakness/generate", json={"user_id": "gen-list-test"}).json()
    assert gen["ok"] is True
    items = client.get("/api/weakness/list", params={"user_id": "gen-list-test"}).json()["items"]
    assert any(item["id"] == gen["id"] for item in items)


def test_chat_prompts_use_six_sections():
    import coach
    import plan_agent

    headers = ("【角色】", "【任务】", "【约束】", "【规则】", "【流程】", "【兜底】")
    for prompt in (plan_agent.PLAN_SYSTEM, coach.CHAT_SYSTEM, coach.COURSE_SYSTEM):
        for header in headers:
            assert header in prompt


def test_schema():
    data = client.get("/api/schema").json()
    assert "users" in data["summary"]
    assert "order_items" in data["summary"]


def test_exercise_hides_reference():
    data = client.get("/api/exercises/join_01").json()
    assert data["question"]
    assert len(data["hints"]) == 3
    assert "reference_sql" not in data


def test_execute_correct():
    data = client.post("/api/execute", json={"exercise_id": "join_01", "sql": RIGHT_JOIN_01}).json()
    assert data["ok"] is True
    assert data["match"] is True


def test_execute_wrong_values():
    data = client.post(
        "/api/execute",
        json={"exercise_id": "join_01", "sql": "SELECT name FROM users"},
    ).json()
    assert data["ok"] is True
    assert data["match"] is False


def test_execute_unknown_column():
    data = client.post(
        "/api/execute",
        json={"exercise_id": "join_01", "sql": "SELECT nope FROM users"},
    ).json()
    assert data["ok"] is False
    assert data["error"]["type"] == "unknown_column"


@pytest.mark.parametrize(
    "sql,expected",
    [
        ("DROP TABLE users", "not_select"),
        ("DELETE FROM orders", "not_select"),
        ("UPDATE users SET city='x'", "not_select"),
        ("INSERT INTO users VALUES(99,'x',NULL,'2024-01-01')", "not_select"),
        ("PRAGMA query_only=0", "not_select"),
        ("ATTACH DATABASE 'x.db' AS x", "not_select"),
        ("VACUUM INTO 'C:/tmp/x.db'", "not_select"),
        ("SELECT 1; SELECT 2", "multiple_statements"),
    ],
)
def test_blocked_sql(sql, expected):
    data = client.post("/api/run_sql", json={"sql": sql}).json()
    assert data["ok"] is False
    assert data["error"]["type"] == expected


def test_timeout_blocked():
    data = client.post(
        "/api/run_sql",
        json={"sql": "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT count(*) FROM c"},
    ).json()
    assert data["ok"] is False
    assert data["error"]["type"] == "timeout"


def test_solution_returns_reference():
    data = client.get("/api/exercises/join_03/solution").json()
    assert "LEFT JOIN" in data["reference_sql"].upper()
    assert len(data["rows"]) == 2


def test_agent_flow():
    start = client.post("/api/agent/start", json={"session_id": "t1", "exercise_id": "join_03"}).json()
    assert start["attempts"] == 0

    wrong = client.post(
        "/api/agent/submit",
        json={"session_id": "t1", "sql": "SELECT name FROM users"},
    ).json()
    assert wrong["match"] is False
    assert wrong["attempts"] == 1

    right = client.post(
        "/api/agent/submit",
        json={
            "session_id": "t1",
            "sql": "SELECT u.name FROM users u LEFT JOIN orders o ON o.user_id = u.id WHERE o.id IS NULL ORDER BY u.id",
        },
    ).json()
    assert right["match"] is True
    assert right["next_exercise_id"] is not None


def test_agent_reveals_after_three_attempts():
    client.post("/api/agent/start", json={"session_id": "t2", "exercise_id": "join_01"})
    for _ in range(3):
        data = client.post("/api/agent/submit", json={"session_id": "t2", "sql": "SELECT 1"}).json()
    assert data["reveal_answer"] is True


def test_interview_report():
    data = client.post(
        "/api/interview/submit",
        json={
            "exercise_id": "iv_hard_05",
            "sql": (
                "WITH m AS (SELECT substr(created_at, 1, 7) AS ym, SUM(amount) AS gmv FROM orders GROUP BY ym) "
                "SELECT ym, gmv, ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY ym)) / LAG(gmv) OVER (ORDER BY ym), 2) "
                "AS mom FROM m ORDER BY ym"
            ),
            "elapsed_s": 30,
        },
    ).json()
    assert data["ok"] is True
    assert data["score"] >= 70
    assert data["breakdown"]["correctness"] == 40
    assert data["suggest_section"]


def test_interview_bank_is_10():
    from fastapi.testclient import TestClient

    resp = TestClient(main.app).get("/api/health").json()
    assert resp["interview"] >= 60


def test_interview_round():
    start = client.post("/api/interview/round/start", json={}).json()
    assert len(start["questions"]) == 3
    assert len(start["questions"]) == 3
    assert all(q["difficulty"] >= 3 for q in start["questions"])

    answers = [{"exercise_id": q["exercise_id"], "sql": "SELECT 1"} for q in start["questions"]]
    report = client.post("/api/interview/round/submit", json={"answers": answers}).json()
    assert report["ok"] is True
    assert report["count"] == 3
    assert "average" in report


def test_wrong_collection_auto_add_and_clear():
    user = "pytest-user"
    client.post("/api/agent/start", json={"session_id": "w1", "exercise_id": "join_01"})
    client.post("/api/agent/submit", json={"session_id": "w1", "sql": "SELECT 1", "user_id": user})

    wrong = client.get("/api/user/wrong", params={"user_id": user}).json()["items"]
    assert any(item["exercise_id"] == "join_01" for item in wrong)

    client.post("/api/agent/submit", json={"session_id": "w1", "sql": RIGHT_JOIN_01, "user_id": user})
    wrong_after = client.get("/api/user/wrong", params={"user_id": user}).json()["items"]
    assert not any(item["exercise_id"] == "join_01" for item in wrong_after)


def test_favorite_toggle():
    user = "pytest-fav"

    def ids() -> set[str]:
        items = client.get("/api/user/favorites", params={"user_id": user}).json()["items"]
        return {i["exercise_id"] for i in items}

    before = ids()
    first = client.post("/api/user/favorite", json={"user_id": user, "exercise_id": "join_02"}).json()
    after_first = ids()
    assert (first["favorited"] is True and "join_02" in after_first) or (
        first["favorited"] is False and "join_02" not in after_first
    )
    client.post("/api/user/favorite", json={"user_id": user, "exercise_id": "join_02"})
    assert ids() == before


def test_multi_dataset_and_agent_trace():
    health = client.get("/api/health").json()
    assert len(health["datasets"]) >= 10
    data = client.post("/api/run_sql", json={"sql": "SELECT COUNT(*) FROM scores", "dataset": "school"}).json()
    assert data["ok"] and data["rows"][0][0] > 0

    ex = client.get("/api/exercises/sch_01").json()
    assert ex["dataset"] == "school"

    trace = client.post(
        "/api/agent/trace",
        json={"goal": "看看错哪了", "exercise_id": "join_03", "sql": "SELECT 1"},
    ).json()
    assert trace["ok"] is True
    assert trace["steps"] >= 2
    assert trace["planner"] in ("rule", "llm")
