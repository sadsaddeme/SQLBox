"""Agent 配置中心：模型、温度、步数、超时、路由、成本上限。

配置优先级：环境变量 > data/agent_config.json > 内置默认值。
所有参数都能通过 /api/agent/config 查看和热更新，不用重启。
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
PATH = DATA / "agent_config.json"

DEFAULTS: dict = {
    "version": 2,
    "models": {
        "default": "deepseek-chat",
        "planner": "deepseek-chat",
        "judge": "rule",
    },
    "temperature": {
        "hint": 0.2,
        "diagnosis": 0.2,
        "interview_note": 0.3,
        "review": 0.3,
        "plan": 0.5,
        "chat": 0.4,
        "generate": 0.4,
        "planner": 0.1,
        "default": 0.3,
    },
    "max_tokens": {
        "hint": 300,
        "diagnosis": 250,
        "interview_note": 300,
        "review": 500,
        "plan": 500,
        "chat": 400,
        "generate": 600,
        "planner": 300,
        "default": 400,
    },
    "limits": {
        "max_steps": 5,
        "timeout_s": 15,
        "daily_call_limit": 500,
        "cache_ttl_s": 600,
    },
    "routing": {
        "planner": "auto",          # auto | rule | llm
        "hint_llm_min_attempts": 1,
        "llm_fallback": True,
    },
    "hint_policy": {
        "levels": 3,
        "reveal_after": 3,
        "llm_rewrite": True,
    },
}

_lock = threading.Lock()
_cache: dict[str, tuple[float, str]] = {}
_calls: dict[str, int] = {}
_latency: dict[str, list[int]] = {}
_day = time.strftime("%Y-%m-%d")


def _deep_merge(base: dict, patch: dict) -> dict:
    out = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load() -> dict:
    cfg = json.loads(json.dumps(DEFAULTS))
    if PATH.exists():
        try:
            cfg = _deep_merge(cfg, json.loads(PATH.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            pass
    # 环境变量覆盖
    if os.getenv("LLM_MODEL"):
        cfg["models"]["default"] = os.environ["LLM_MODEL"]
    if os.getenv("AGENT_MAX_STEPS"):
        try:
            cfg["limits"]["max_steps"] = max(1, min(10, int(os.environ["AGENT_MAX_STEPS"])))
        except ValueError:
            pass
    if os.getenv("AGENT_PLANNER"):
        cfg["routing"]["planner"] = os.environ["AGENT_PLANNER"]
    return cfg


def save(patch: dict) -> dict:
    cfg = _deep_merge(load(), patch)
    _validate(cfg)
    DATA.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return cfg


def _validate(cfg: dict) -> None:
    planner = cfg["routing"]["planner"]
    if planner not in {"auto", "rule", "llm"}:
        raise ValueError("routing.planner 只能是 auto / rule / llm")
    steps = int(cfg["limits"]["max_steps"])
    if not 1 <= steps <= 10:
        raise ValueError("limits.max_steps 必须在 1–10")
    for task, value in cfg["temperature"].items():
        if not 0.0 <= float(value) <= 1.5:
            raise ValueError(f"temperature.{task} 超出 0–1.5")
    for task, value in cfg["max_tokens"].items():
        if not 50 <= int(value) <= 4000:
            raise ValueError(f"max_tokens.{task} 超出 50–4000")


def params(task: str) -> tuple[float, int]:
    cfg = load()
    temp = cfg["temperature"].get(task, cfg["temperature"]["default"])
    tokens = cfg["max_tokens"].get(task, cfg["max_tokens"]["default"])
    return float(temp), int(tokens)


def cache_get(key: str) -> str | None:
    cfg = load()
    ttl = int(cfg["limits"]["cache_ttl_s"])
    if ttl <= 0:
        return None
    hit = _cache.get(key)
    if hit and time.time() - hit[0] <= ttl:
        return hit[1]
    return None


def cache_set(key: str, value: str) -> None:
    if len(_cache) > 500:
        _cache.clear()
    _cache[key] = (time.time(), value)


def record(task: str, elapsed_ms: int) -> None:
    global _day
    today = time.strftime("%Y-%m-%d")
    if today != _day:
        _calls.clear()
        _latency.clear()
        _day = today
    _calls[task] = _calls.get(task, 0) + 1
    _latency.setdefault(task, []).append(elapsed_ms)
    _latency[task] = _latency[task][-200:]


def budget_left() -> int:
    cfg = load()
    return max(0, int(cfg["limits"]["daily_call_limit"]) - sum(_calls.values()))


def stats() -> dict:
    return {
        "day": _day,
        "calls": dict(_calls),
        "total_calls": sum(_calls.values()),
        "cache_entries": len(_cache),
        "avg_ms": {task: int(sum(values) / len(values)) for task, values in _latency.items() if values},
        "budget_left": budget_left(),
    }
