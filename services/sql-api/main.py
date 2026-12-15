"""SQLBox API：SQL 沙箱 + 教练 agent + 面试。"""
from __future__ import annotations

import config  # noqa: F401  先加载 .env

import json
import logging
import os
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

import coach
import comparator
import agent_core
import exercises
import interview
import llm
import observability
import question_agent
import sandbox
import security
import user_state
from sandbox import SandboxError

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("sqlbox")

app = FastAPI(title="SQLBox API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=security.origins(),
    allow_methods=["*"],
    allow_headers=["*", "X-API-Key", "X-Request-ID"],
)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    request_id = getattr(request.state, "request_id", uuid.uuid4().hex[:12])
    return JSONResponse(
        {"detail": exc.detail, "request_id": request_id},
        status_code=exc.status_code,
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    request_id = getattr(request.state, "request_id", uuid.uuid4().hex[:12])
    return JSONResponse(
        {"detail": "invalid request", "errors": exc.errors()[:3], "request_id": request_id},
        status_code=422,
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", uuid.uuid4().hex[:12])
    log.error(json.dumps({
        "request_id": request_id,
        "error": type(exc).__name__,
        "message": str(exc)[:200],
        "path": request.url.path,
    }, ensure_ascii=False))
    return JSONResponse(
        {"detail": "internal error", "request_id": request_id},
        status_code=500,
        headers={"X-Request-ID": request_id},
    )


@app.middleware("http")
async def guard(request: Request, call_next):
    """API Key + 限流 + request_id + JSON 访问日志。"""
    request_id = uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    started = time.monotonic()
    path = request.url.path
    ip = request.client.host if request.client else "unknown"
    if os.getenv("SQLBOX_TRUST_PROXY", "").strip() in {"1", "true", "yes"}:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            ip = forwarded.split(",")[0].strip()

    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > 1_000_000:
        return JSONResponse(
            {"detail": "request body too large", "request_id": request_id},
            status_code=413,
            headers={"X-Request-ID": request_id},
        )

    if path.startswith("/api") and path != "/api/health":
        if not security.check_key(request.headers.get("X-API-Key")):
            return JSONResponse(
                {"detail": "invalid api key", "request_id": request_id},
                status_code=401,
                headers={"X-Request-ID": request_id},
            )
        if not security.allow(ip):
            return JSONResponse(
                {"detail": "rate limit exceeded, retry in 60s", "request_id": request_id},
                status_code=429,
                headers={"X-Request-ID": request_id, "Retry-After": "60"},
            )

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    log.info(json.dumps({
        "ts": round(time.time(), 3),
        "request_id": request_id,
        "method": request.method,
        "path": path,
        "status": response.status_code,
        "ms": int((time.monotonic() - started) * 1000),
        "ip": ip,
    }, ensure_ascii=False))
    observability.record_request(
        request_id, request.method, path, response.status_code,
        int((time.monotonic() - started) * 1000), ip,
    )
    return response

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


def _curated_count() -> int:
    """公开题库数量：不含查缺补漏的私有生成题。"""
    return sum(1 for e in _EXERCISES if not e.id.startswith("weak_"))


@app.get("/api/health")
def health() -> dict:
    from datasets import DATASETS

    return {
        "status": "ok",
        "exercises": _curated_count(),
        "interview": len(_INTERVIEW),
        "datasets": [{"key": k, "label": v["label"]} for k, v in DATASETS.items()],
        "llm": "configured" if llm.enabled() else "absent",
        "security": security.status(),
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
        "total": _curated_count(),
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
    try:
        return coach.start(body.session_id, body.exercise_id)
    except KeyError as exc:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="题目不存在或已下架") from exc


@app.post("/api/agent/submit")
def agent_submit(body: AgentSubmitIn) -> dict:
    result = coach.submit(body.session_id, body.sql)
    result["wrong_saved"] = False
    if body.user_id:
        user_state.record_attempt(body.user_id, result["exercise_id"], bool(result.get("match")))
        if result.get("match"):
            user_state.clear_wrong(body.user_id, result["exercise_id"])
        elif user_state.auto_wrong_enabled(body.user_id):
            user_state.record_wrong(body.user_id, result["exercise_id"], body.sql)
            result["wrong_saved"] = True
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
    result = agent_core.run(
        goal=body.goal,
        exercise_id=body.exercise_id,
        sql=body.sql,
        dataset=body.dataset,
    )
    observability.record_run(
        planner=result.get("planner", ""),
        steps=result.get("steps", 0),
        stop_reason=result.get("stop_reason", ""),
        elapsed_ms=result.get("elapsed_ms", 0),
        goal_len=len(body.goal or ""),
        ok=bool(result.get("ok")),
    )
    return result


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

    return {"ok": True, **agent_settings.stats(), "observability": observability.summary()}


@app.get("/api/observability/summary")
def observability_summary() -> dict:
    return {"ok": True, **observability.summary()}


# ---------- Wiki / RAG ----------


@app.get("/api/wiki/search")
def wiki_search(q: str, k: int = 3) -> dict:
    import wiki_agent

    k = max(1, min(k, 10))
    hits = wiki_agent.search(q, k)
    return {"ok": True, "hits": hits, "citations": wiki_agent.citations(hits)}


@app.get("/api/wiki/stats")
def wiki_stats() -> dict:
    import wiki_agent

    return {"ok": True, **wiki_agent.stats()}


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


def _enrich_item(entry: dict) -> dict:
    """给收藏/错题补上题干、分类、来源；练习题和面试题都要认。"""
    eid = entry["exercise_id"]
    try:
        ex = exercises.get(eid)
        entry.update({
            "topic": ex.topic,
            "dataset": ex.dataset,
            "question": ex.question[:60],
            "available": True,
            "source": "practice",
        })
        return entry
    except KeyError:
        pass
    try:
        q = interview.get(eid)
        entry.update({
            "topic": q.get("topic", "面试"),
            "dataset": q.get("dataset", "shop"),
            "question": q.get("question", "")[:60],
            "available": True,
            "source": "interview",
        })
        return entry
    except KeyError:
        entry.update({
            "topic": "",
            "dataset": "",
            "question": "",
            "available": False,
            "source": "unknown",
        })
        return entry


@app.get("/api/user/favorites")
def user_favorites(user_id: str) -> dict:
    items = []
    for item in user_state.favorite_items(user_id):
        items.append(_enrich_item(dict(item)))
    return {"items": items}


@app.post("/api/user/note")
def user_note(body: NoteIn) -> dict:
    user_state.set_note(body.user_id, body.exercise_id, body.note)
    return {"ok": True}


# ---------- 查缺补漏 ----------


class WeaknessIn(BaseModel):
    user_id: str


@app.post("/api/weakness/generate")
def weakness_generate(body: WeaknessIn) -> dict:
    import generated_store
    import weakness_agent

    if generated_store.count_today(body.user_id) >= generated_store.DAILY_LIMIT:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=429,
            detail=f"今天的生成次数已用完（{generated_store.DAILY_LIMIT} 道），明天再来。",
        )
    item = weakness_agent.generate(body.user_id)
    if not item:
        return {"ok": False, "error": {"type": "generate_failed", "message": "生成失败，再试一次。"}}
    item["remaining_today"] = max(
        0, generated_store.DAILY_LIMIT - generated_store.count_today(body.user_id)
    )
    return {"ok": True, **item}


class WeaknessSubmitIn(BaseModel):
    user_id: str
    question_id: str
    sql: str = ""
    elapsed_s: float = 0.0


class WeaknessSolutionIn(BaseModel):
    user_id: str
    question_id: str


@app.post("/api/weakness/submit")
def weakness_submit(body: WeaknessSubmitIn) -> dict:
    """查缺补漏的题：私有、即时可答，用面试的四维评分。"""
    import generated_store

    if generated_store.is_hidden(body.question_id):
        from fastapi import HTTPException

        raise HTTPException(status_code=410, detail="这道题已被举报隐藏")
    if not generated_store.owner_of(body.question_id):
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="题目不存在")
    if generated_store.owner_of(body.question_id) != body.user_id:
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="这是别人的私有题")

    ex = exercises.get(body.question_id)
    report = interview.submit(
        body.question_id,
        body.sql,
        body.elapsed_s,
        question={
            "id": ex.id,
            "question": ex.question,
            "topic": ex.topic,
            "difficulty": ex.difficulty,
            "reference_sql": ex.reference_sql,
            "dataset": ex.dataset,
        },
        expected=exercises.expected(ex.id),
    )
    report.pop("reference_sql", None)
    report["wrong_saved"] = False
    user_state.record_attempt(body.user_id, body.question_id, bool(report.get("match")))
    if not report.get("match") and user_state.auto_wrong_enabled(body.user_id):
        user_state.record_wrong(body.user_id, body.question_id, body.sql)
        report["wrong_saved"] = True
    return report


@app.post("/api/weakness/solution")
def weakness_solution(body: WeaknessSolutionIn) -> dict:
    import generated_store

    if generated_store.is_hidden(body.question_id):
        from fastapi import HTTPException

        raise HTTPException(status_code=410, detail="这道题已被举报隐藏")
    if generated_store.owner_of(body.question_id) != body.user_id:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="题目不存在或不属于你")
    ex = exercises.get(body.question_id)
    return {"ok": True, "sql": ex.reference_sql}


class WeaknessReportIn(BaseModel):
    user_id: str
    question_id: str
    reason: str = ""


@app.post("/api/weakness/report")
def weakness_report(body: WeaknessReportIn) -> dict:
    import generated_store

    if generated_store.is_hidden(body.question_id):
        from fastapi import HTTPException

        raise HTTPException(status_code=410, detail="这道题已被隐藏")
    result = generated_store.report(body.question_id, body.user_id, body.reason)
    return {"ok": True, **result}


@app.get("/api/weakness/list")
def weakness_list(user_id: str) -> dict:
    """当前用户生成过的私有综合题（新→旧）。"""
    import generated_store

    items = []
    for item in generated_store.load_raw():
        if item.get("owner") != user_id or item.get("hidden"):
            continue
        eid = item["id"]
        try:
            exercises.get(eid)
            available = True
        except KeyError:
            available = False
        items.append({
            "id": eid,
            "question": item.get("question", ""),
            "topic": item.get("topic", "综合案例"),
            "dataset": item.get("dataset", "shop"),
            "created_at": item.get("created_at"),
            "available": available,
        })
    items.reverse()
    return {"items": items[:100]}


class PlanIn(BaseModel):
    user_id: str
    message: str = ""


@app.post("/api/plan/chat")
def plan_chat(body: PlanIn) -> dict:
    import plan_agent

    return {"ok": True, "reply": plan_agent.reply(body.user_id, body.message)}


@app.get("/api/user/wrong")
def user_wrong(user_id: str) -> dict:
    return {"items": [_enrich_item(dict(item)) for item in user_state.list_wrong(user_id)]}


@app.get("/api/user/mastery")
def user_mastery(user_id: str) -> dict:
    return user_state.mastery(user_id, _curated_count())


@app.post("/api/user/wrong/clear")
def user_wrong_clear(body: FavoriteIn) -> dict:
    user_state.clear_wrong(body.user_id, body.exercise_id)
    return {"ok": True}


class PrefsIn(BaseModel):
    user_id: str
    auto_wrong: bool = True


@app.get("/api/user/prefs")
def user_prefs_get(user_id: str) -> dict:
    return {"ok": True, **user_state.get_prefs(user_id)}


@app.post("/api/user/prefs")
def user_prefs_set(body: PrefsIn) -> dict:
    return {"ok": True, **user_state.set_auto_wrong(body.user_id, body.auto_wrong)}


# ---------- 面试 ----------


@app.post("/api/interview/start")
def interview_start(body: InterviewStartIn) -> dict:
    return interview.start(body.exercise_id)


@app.post("/api/interview/generate")
def interview_generate(body: "GenerateIn | None" = None) -> dict:
    """AI 出题已收敛到「查缺补漏」；正式面试只抽人工审过的题。"""
    return {
        "ok": False,
        "error": {
            "type": "moved",
            "message": "AI 出题已移到「查缺补漏」，正式面试只使用已审核的题目。",
        },
    }


@app.post("/api/interview/submit")
def interview_submit(body: InterviewSubmitIn) -> dict:
    report = interview.submit(body.exercise_id, body.sql, body.elapsed_s)
    report["wrong_saved"] = False
    if body.user_id:
        user_state.record_attempt(body.user_id, body.exercise_id, bool(report.get("match")))
        if report.get("match"):
            user_state.clear_wrong(body.user_id, body.exercise_id)
        elif user_state.auto_wrong_enabled(body.user_id):
            user_state.record_wrong(body.user_id, body.exercise_id, body.sql)
            report["wrong_saved"] = True
    return report


@app.post("/api/interview/round/start")
def interview_round_start() -> dict:
    return interview.start_round()


@app.post("/api/interview/round/submit")
def interview_round_submit(body: RoundSubmitIn) -> dict:
    result = interview.grade_round([a.model_dump() for a in body.answers])
    result["wrong_saved"] = False
    if body.user_id:
        for answer, report in zip(body.answers, result.get("reports", [])):
            user_state.record_attempt(body.user_id, answer.exercise_id, bool(report.get("match")))
            if report.get("match"):
                user_state.clear_wrong(body.user_id, answer.exercise_id)
            elif user_state.auto_wrong_enabled(body.user_id):
                user_state.record_wrong(body.user_id, answer.exercise_id, answer.sql)
                result["wrong_saved"] = True
    return result


@app.post("/api/interview/review")
def interview_review(body: ReviewIn) -> dict:
    return {"ok": True, "review": interview.review(body.reports)}
