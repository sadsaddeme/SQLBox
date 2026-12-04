"""Agent 核心：工具注册表 + ReAct 循环 + 可回放轨迹。

和 coach.py 的分工：
- coach.py 是"产品状态机"，负责对错判定与提示等级；
- 本模块是"agent 运行时"，负责"选工具 → 调工具 → 看结果 → 再决策"，
  每一步都记录 trace，便于调试和展示。

没有 LLM key 时使用确定性规划器（rule planner），有 key 时走 ReAct。
"""
from __future__ import annotations

import json
import time

import agent_settings
import comparator
import exercises
import llm
import sandbox

MAX_STEPS = 5

# 工具注册表：name -> {description, parameters(JSON Schema), fn}
TOOLS: dict[str, dict] = {
    "get_exercise": {
        "description": "取当前题目的题干、提示、表结构（不含答案）",
        "parameters": {"type": "object", "properties": {}},
    },
    "run_sql": {
        "description": "在只读沙箱执行一条 SELECT，返回列、行、耗时",
        "parameters": {
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "单条 SELECT"}},
            "required": ["sql"],
        },
    },
    "compare_result": {
        "description": "把用户 SQL 的执行结果与标准答案比对，返回 match 与差异说明",
        "parameters": {
            "type": "object",
            "properties": {"sql": {"type": "string"}},
            "required": ["sql"],
        },
    },
    "get_hint": {
        "description": "按当前提示等级取一条提示（1 概念 / 2 方向 / 3 答案）",
        "parameters": {"type": "object", "properties": {}},
    },
    "search_wiki": {
        "description": "检索课程/数据集/错误知识卡（RAG），返回带卡片 id 的片段，用于引用",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "要查的概念或报错"}},
            "required": ["query"],
        },
    },
}


def tool_schemas() -> list[dict]:
    return [
        {"name": name, "description": spec["description"], "parameters": spec["parameters"]}
        for name, spec in TOOLS.items()
    ]


def _short(value, limit: int = 160):
    text = json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + "…"


def call_tool(name: str, args: dict, ctx: dict) -> dict:
    """执行一个工具。所有异常都转成 {ok: False, error}，由 agent 决定下一步。"""
    dataset = ctx.get("dataset", "shop")
    try:
        if name == "get_exercise":
            ex = exercises.get(ctx["exercise_id"])
            return {
                "ok": True,
                "question": ex.question,
                "topic": ex.topic,
                "difficulty": ex.difficulty,
                "hints_count": len(ex.hints),
                "schema": exercises.public(ex.id)["schema"],
            }
        if name == "run_sql":
            result = sandbox.run_sql(args["sql"], dataset)
            return {
                "ok": True,
                "columns": result["columns"],
                "row_count": result["row_count"],
                "rows": result["rows"][:5],
                "elapsed_ms": result["elapsed_ms"],
            }
        if name == "compare_result":
            ex = exercises.get(ctx["exercise_id"])
            expected = exercises.expected(ex.id)
            actual = sandbox.run_sql(args["sql"], dataset)
            cmp_result = comparator.compare(
                expected["columns"], expected["rows"], actual["columns"], actual["rows"], ex.order_matters
            )
            return {
                "ok": True,
                "match": cmp_result["match"],
                "reason": cmp_result["reason"],
                "detail": cmp_result["detail"],
                "rows_actual": actual["row_count"],
                "rows_expected": expected["row_count"],
            }
        if name == "get_hint":
            ex = exercises.get(ctx["exercise_id"])
            level = max(1, min(int(ctx.get("hint_level", 1)), 3))
            return {"ok": True, "level": level, "hint": ex.hints[level - 1]}
        if name == "search_wiki":
            import wiki_agent

            hits = wiki_agent.search(str(args.get("query", "")), 3)
            return {"ok": True, "hits": hits, "citations": wiki_agent.citations(hits)}
        return {"ok": False, "error": f"unknown tool: {name}"}
    except sandbox.SandboxError as exc:
        return {"ok": False, "error": f"{exc.type}: {exc.message}"}
    except KeyError:
        return {"ok": False, "error": f"unknown exercise: {ctx.get('exercise_id')}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _rule_plan(goal: str, sql: str | None) -> list[tuple[str, dict]]:
    """没有模型时的确定性规划：先看题，再执行，再比对，最后给提示。"""
    plan: list[tuple[str, dict]] = [("get_exercise", {})]
    if sql:
        plan.append(("run_sql", {"sql": sql}))
        plan.append(("compare_result", {"sql": sql}))
        if any(word in goal for word in ("提示", "不会", "卡住", "怎么")):
            plan.append(("get_hint", {}))
    return plan


def _llm_plan(goal: str, ctx: dict, history: list[dict]) -> dict | None:
    if not llm.enabled():
        return None
    system = (
        "你是一个 SQL 教练 agent。每一步只能输出一个 JSON 动作："
        '{"tool":"工具名","args":{...}} 或 {"final":"最终回答"}。'
        "规则：最多 3 次工具调用；一旦拿到 compare_result 或 get_hint 的结果，必须立刻输出 final，"
        "不要重复调用同一个工具。"
        "可用工具和参数如下：\n" + json.dumps(tool_schemas(), ensure_ascii=False)
    )
    user = (
        f"目标：{goal}\n当前题目：{ctx['exercise_id']}\n数据集：{ctx.get('dataset', 'shop')}\n"
        f"已执行的步骤：{json.dumps(history, ensure_ascii=False, default=str)[:1200]}"
    )
    raw = llm.complete(system, user, task="planner")
    if not raw:
        return None
    try:
        start, end = raw.find("{"), raw.rfind("}") + 1
        return json.loads(raw[start:end])
    except Exception:  # noqa: BLE001
        return None


def workflow_spec() -> dict:
    """显式工作流：给前端/文档/面试看的可执行状态机。"""
    cfg = agent_settings.load()
    return {
        "name": "sql_coach_agent",
        "version": 2,
        "states": [
            {"id": "start", "type": "entry"},
            {"id": "load_exercise", "type": "tool", "tool": "get_exercise"},
            {"id": "execute", "type": "tool", "tool": "run_sql"},
            {"id": "compare", "type": "tool", "tool": "compare_result"},
            {"id": "pass", "type": "terminal"},
            {"id": "diagnose", "type": "llm", "task": "hint"},
            {"id": "hint", "type": "tool", "tool": "get_hint"},
            {"id": "end", "type": "terminal"},
        ],
        "transitions": [
            {"from": "start", "to": "load_exercise"},
            {"from": "load_exercise", "to": "execute", "when": "has_sql"},
            {"from": "load_exercise", "to": "end", "when": "no_sql"},
            {"from": "execute", "to": "compare"},
            {"from": "compare", "to": "pass", "when": "match"},
            {"from": "compare", "to": "diagnose", "when": "mismatch"},
            {"from": "diagnose", "to": "hint", "when": "hint_level < 3"},
            {"from": "hint", "to": "end"},
            {"from": "pass", "to": "end"},
        ],
        "guards": {
            "max_steps": int(cfg["limits"]["max_steps"]),
            "timeout_s": int(cfg["limits"]["timeout_s"]),
            "planner": cfg["routing"]["planner"],
            "read_only_sandbox": True,
        },
    }


def run(goal: str, exercise_id: str, sql: str | None = None, dataset: str = "shop",
        hint_level: int = 1, max_steps: int | None = None) -> dict:
    """运行 agent，返回 {answer, trace, steps, stop_reason}。"""
    cfg = agent_settings.load()
    if max_steps is None:
        max_steps = int(cfg["limits"]["max_steps"])
    mode = cfg["routing"].get("planner", "auto")
    used_llm = llm.enabled() and mode != "rule"

    ctx = {"exercise_id": exercise_id, "dataset": dataset, "hint_level": hint_level}
    trace: list[dict] = []
    started = time.monotonic()
    answer = ""
    stop_reason = "max_steps"

    if used_llm:
        for step in range(1, max_steps + 1):
            action = _llm_plan(goal, ctx, trace)
            if not action:
                stop_reason = "no_action"
                break
            if "final" in action:
                answer = str(action["final"])
                trace.append({"step": step, "tool": "final", "args": {}, "ok": True,
                              "observation": answer[:160], "ms": 0})
                stop_reason = "final"
                break
            name = action.get("tool")
            args = action.get("args") or {}
            step_started = time.monotonic()
            observation = call_tool(name, args, ctx)
            trace.append({
                "step": step,
                "tool": name,
                "args": args,
                "ok": observation.get("ok", False),
                "observation": _short(observation),
                "ms": int((time.monotonic() - step_started) * 1000),
            })
            if not answer:
                answer = _compose_answer(trace, goal)
        if not answer:
            answer = _compose_answer(trace, goal)
    else:
        for step, (name, args) in enumerate(_rule_plan(goal, sql), start=1):
            step_started = time.monotonic()
            observation = call_tool(name, args, ctx)
            trace.append({
                "step": step,
                "tool": name,
                "args": args,
                "ok": observation.get("ok", False),
                "observation": _short(observation),
                "ms": int((time.monotonic() - step_started) * 1000),
            })
        answer = _compose_answer(trace, goal)
        stop_reason = "final"

    return {
        "ok": True,
        "answer": answer,
        "trace": trace,
        "steps": len(trace),
        "planner": "llm" if used_llm else "rule",
        "planner_requested": mode,
        "stop_reason": stop_reason,
        "workflow": "sql_coach_agent/v2",
        "elapsed_ms": int((time.monotonic() - started) * 1000),
    }


def _compose_answer(trace: list[dict], goal: str) -> str:
    for item in reversed(trace):
        if not item["ok"]:
            return f"工具 {item['tool']} 失败了：{item['observation']}"
        if item["tool"] == "compare_result":
            if '"match": true' in item["observation"]:
                return "结果和标准答案一致，这道题通过了。"
            return "结果和标准答案不一致，先看行数/列数差异，再检查连接条件和过滤条件。"
        if item["tool"] == "get_hint":
            return "先按提示改一版，再提交看看。"
        if item["tool"] == "run_sql":
            return "SQL 能执行，但还没有和标准答案比对。"
    return "我已经看过题目和表结构，你可以把 SQL 发给我，我来帮你比对。"
