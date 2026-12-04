"""SQLBox API：SQL 沙箱 + 教练 agent + 面试。"""
from __future__ import annotations

import config  # noqa: F401  先加载 .env

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import coach
import comparator
import agent_core
import exercises
import interview
import llm
import question_agent
import sandbox
import user_state
from sandbox import SandboxError

app = FastAPI(title="SQLBox API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 启动即校验题库：任何一条 reference_sql 跑不出来 -> 直接启动失败
_EXERCISES = exercises.load()
_INTERVIEW = interview.load()

# 把查缺补漏生成过的题恢复到题库（重启后错题/收藏仍可打开）
import generated_store  # noqa: E402

_GENERATED = generated_store.load_into_registry()

# ---------- 入参 ----------


class ExecuteIn(BaseModel):
    exercise_id: str
    sql: str = Field(min_length=1, max_length=4000)


class RunSqlIn(BaseModel):
    sql: str = Field(min_length=1, max_length=4000)
    dataset: str = "shop"


class AgentStartIn(BaseModel):
    session_id: str | None = None
    exercise_id: str | None = None


class AgentSubmitIn(BaseModel):
    session_id: str
    sql: str = Field(min_length=1, max_length=4000)
    user_id: str | None = None


class SessionIn(BaseModel):
    session_id: str


class ChatIn(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=1000)
    context: str | None = Field(default=None, max_length=4000)


class InterviewStartIn(BaseModel):
    exercise_id: str | None = None


class InterviewSubmitIn(BaseModel):
    exercise_id: str
    sql: str = Field(min_length=1, max_length=4000)
    elapsed_s: float = 0.0
    user_id: str | None = None


class AnswerIn(BaseModel):
    exercise_id: str
    sql: str = Field(default="", max_length=4000)
    elapsed_s: float = 0.0


class RoundSubmitIn(BaseModel):
    answers: list[AnswerIn] = Field(min_length=1, max_length=5)
    user_id: str | None = None


class GenerateIn(BaseModel):
    user_id: str | None = None


class ReviewIn(BaseModel):
    reports: list[dict]


# ---------- 基础 ----------


@app.get("/api/health")
def health() -> dict:
    from datasets import DATASETS

    return {
        "status": "ok",
        "exercises": len(_EXERCISES),
        "interview": len(_INTERVIEW),
        "datasets": [{"key": k, "label": v["label"]} for k, v in DATASETS.items()],
        "llm": "configured" if llm.enabled() else "absent",
        "db": sandbox.DB_PATH.name,
    }


@app.get("/api/schema")
def schema(dataset: str = "shop") -> dict:
    return {"summary": sandbox.schema_summary(dataset), "dataset": dataset}


@app.get("/api/preview")
def preview(limit: int = 5, dataset: str = "shop") -> dict:
    """各表前 N 行，给课程和练习页展示「原表」。"""
    from datasets import tables

    limit = max(1, min(limit, 20))
    out: dict[str, dict] = {}
    for table in tables(dataset):
        result = sandbox.run_sql(f"SELECT * FROM {table} LIMIT {limit}", dataset)
        out[table] = {"columns": result["columns"], "rows": result["rows"]}
    return {"tables": out, "dataset": dataset}


@app.get("/api/exercises")
def list_exercises() -> dict:
    return {
        "total": len(_EXERCISES),
        "items": [
            {"id": e.id, "topic": e.topic, "difficulty": e.difficulty, "dataset": e.dataset}
            for e in _EXERCISES
        ],
    }


@app.get("/api/exercises/{exercise_id}")
def get_exercise(exercise_id: str) -> dict:
    try:
        return exercises.public(exercise_id)
    except KeyError:
        return {"ok": False, "error": {"type": "not_found", "message": "没有这道题"}}


@app.get("/api/exercises/{exercise_id}/solution")
def get_solution(exercise_id: str) -> dict:
    try:
        return exercises.solution(exercise_id)
    except KeyError:
        return {"ok": False, "error": {"type": "not_found", "message": "没有这道题"}}


# ---------- 直接执行（课程例子、调试） ----------


@app.post("/api/run_sql")
def run_sql(body: RunSqlIn) -> dict:
    try:
        return sandbox.run_sql(body.sql, body.dataset)
    except SandboxError as exc:
        return {"ok": False, "error": {"type": exc.type, "message": exc.message, "hint": exc.hint}}


@app.post("/api/execute")
def execute(body: ExecuteIn) -> dict:
    try:
        ex = exercises.get(body.exercise_id)
    except KeyError:
        return {"ok": False, "error": {"type": "not_found", "message": "没有这道题"}}
    try:
        result = sandbox.run_sql(body.sql, ex.dataset)
    except SandboxError as exc:
        return {"ok": False, "error": {"type": exc.type, "message": exc.message, "hint": exc.hint}}

    expected = exercises.expected(ex.id)
    cmp_result = comparator.compare(
        expected["columns"], expected["rows"], result["columns"], result["rows"], ex.order_matters
    )
    result.update({"match": cmp_result["match"], "detail": cmp_result["detail"]})
    return result


# ---------- 教练 agent ----------


@app.post("/api/agent/start")
def agent_start(body: AgentStartIn) -> dict:
    return coach.start(body.session_id, body.exercise_id)


@app.post("/api/agent/submit")
def agent_submit(body: AgentSubmitIn) -> dict:
    result = coach.submit(body.session_id, body.sql)
    if body.user_id:
        user_state.record_attempt(body.user_id, result["exercise_id"], bool(result.get("match")))
        if result.get("match"):
            user_state.clear_wrong(body.user_id, result["exercise_id"])
        else:
            user_state.record_wrong(body.user_id, result["exercise_id"], body.sql)
    return result


@app.post("/api/agent/hint")
def agent_hint(body: SessionIn) -> dict:
    return coach.hint(body.session_id)


@app.post("/api/agent/chat")
def agent_chat(body: ChatIn) -> dict:
    return coach.chat(body.session_id, body.message, body.context)


# ---------- Agent 运行时（工具调用轨迹） ----------


class AgentTraceIn(BaseModel):
    goal: str = Field(min_length=1, max_length=500)
    exercise_id: str
    sql: str | None = Field(default=None, max_length=4000)
    dataset: str = "shop"


@app.post("/api/agent/trace")
def agent_trace(body: AgentTraceIn) -> dict:
    return agent_core.run(
        goal=body.goal,
        exercise_id=body.exercise_id,
        sql=body.sql,
        dataset=body.dataset,
    )


@app.get("/api/agent/tools")
def agent_tools() -> dict:
    return {"tools": agent_core.tool_schemas()}


@app.get("/api/agent/config")
def agent_config_get() -> dict:
    import agent_settings

    return {"ok": True, "config": agent_settings.load(), "metrics": agent_settings.stats()}


@app.put("/api/agent/config")
def agent_config_put(body: dict) -> dict:
    import agent_settings

    try:
        cfg = agent_settings.save(body)
    except ValueError as exc:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "config": cfg}


@app.get("/api/agent/workflow")
def agent_workflow() -> dict:
    return {"ok": True, "workflow": agent_core.workflow_spec()}


@app.get("/api/agent/metrics")
def agent_metrics() -> dict:
    import agent_settings

    return {"ok": True, **agent_settings.stats()}


# ---------- 收藏夹 / 错题集 ----------


class FavoriteIn(BaseModel):
    user_id: str
    exercise_id: str
    note: str = ""


class NoteIn(BaseModel):
    user_id: str
    exercise_id: str
    note: str = ""


@app.post("/api/user/favorite")
def user_favorite(body: FavoriteIn) -> dict:
    favorited = user_state.toggle_favorite(body.user_id, body.exercise_id, body.note)
    return {"ok": True, "favorited": favorited}


@app.get("/api/user/favorites")
def user_favorites(user_id: str) -> dict:
    return {"items": user_state.favorite_items(user_id)}


@app.post("/api/user/note")
def user_note(body: NoteIn) -> dict:
    user_state.set_note(body.user_id, body.exercise_id, body.note)
    return {"ok": True}


# ---------- 查缺补漏 ----------


class WeaknessIn(BaseModel):
    user_id: str


@app.post("/api/weakness/generate")
def weakness_generate(body: WeaknessIn) -> dict:
    import weakness_agent

    item = weakness_agent.generate(body.user_id)
    if not item:
        return {"ok": False, "error": {"type": "generate_failed", "message": "生成失败，再试一次。"}}
    return {"ok": True, **item}


class PlanIn(BaseModel):
    user_id: str
    message: str = ""


@app.post("/api/plan/chat")
def plan_chat(body: PlanIn) -> dict:
    import plan_agent

    return {"ok": True, "reply": plan_agent.reply(body.user_id, body.message)}


@app.get("/api/user/wrong")
def user_wrong(user_id: str) -> dict:
    return {"items": user_state.list_wrong(user_id)}


@app.get("/api/user/mastery")
def user_mastery(user_id: str) -> dict:
    return user_state.mastery(user_id, len(_EXERCISES))


@app.post("/api/user/wrong/clear")
def user_wrong_clear(body: FavoriteIn) -> dict:
    user_state.clear_wrong(body.user_id, body.exercise_id)
    return {"ok": True}


# ---------- 面试 ----------


@app.post("/api/interview/start")
def interview_start(body: InterviewStartIn) -> dict:
    return interview.start(body.exercise_id)


@app.post("/api/interview/generate")
def interview_generate(body: "GenerateIn | None" = None) -> dict:
    """出题 agent：优先按用户错题/收藏生成同考点变式。"""
    import time

    user_id = body.user_id if body else None
    item = question_agent.generate(user_id)
    if not item:
        return {"ok": False, "error": {"type": "generate_failed", "message": "生成失败，再试一次。"}}
    return {
        "ok": True,
        "exercise_id": item["id"],
        "question": item["question"],
        "topic": item["topic"],
        "difficulty": item["difficulty"],
        "dataset": item.get("dataset", "shop"),
        "reason": item.get("reason", ""),
        "schema": sandbox.schema_summary(item.get("dataset", "shop")),
        "time_limit_s": interview.TIME_LIMIT_S,
        "started_at": time.time(),
        "total_score": 100,
        "pass_score": interview.PASS_SCORE,
        "generated": True,
    }


@app.post("/api/interview/submit")
def interview_submit(body: InterviewSubmitIn) -> dict:
    report = interview.submit(body.exercise_id, body.sql, body.elapsed_s)
    if body.user_id:
        user_state.record_attempt(body.user_id, body.exercise_id, bool(report.get("match")))
        if report.get("match"):
            user_state.clear_wrong(body.user_id, body.exercise_id)
        else:
            user_state.record_wrong(body.user_id, body.exercise_id, body.sql)
    return report


@app.post("/api/interview/round/start")
def interview_round_start() -> dict:
    return interview.start_round()


@app.post("/api/interview/round/submit")
def interview_round_submit(body: RoundSubmitIn) -> dict:
    result = interview.grade_round([a.model_dump() for a in body.answers])
    if body.user_id:
        for answer, report in zip(body.answers, result.get("reports", [])):
            user_state.record_attempt(body.user_id, answer.exercise_id, bool(report.get("match")))
            if report.get("match"):
                user_state.clear_wrong(body.user_id, answer.exercise_id)
            else:
                user_state.record_wrong(body.user_id, answer.exercise_id, answer.sql)
    return result


@app.post("/api/interview/review")
def interview_review(body: ReviewIn) -> dict:
    return {"ok": True, "review": interview.review(body.reports)}
