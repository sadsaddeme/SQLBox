"""DeepSeek 适配器：可选。没有 key 时所有函数返回 None，调用方走规则降级。

所有调用都经过配置中心：温度、max_tokens、超时、缓存、每日额度。
"""
from __future__ import annotations

import hashlib
import os
import time

import httpx

import agent_settings

BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()


def enabled() -> bool:
    return bool(API_KEY)


def model_for(task: str) -> str:
    cfg = agent_settings.load()
    if task == "planner":
        return cfg["models"].get("planner") or MODEL
    return cfg["models"].get("default") or MODEL


def complete(system: str, user: str, temperature: float | None = None, max_tokens: int | None = None,
             task: str = "default") -> str | None:
    """返回模型文本；失败一律返回 None（绝不抛异常打断判题）。"""
    if not enabled():
        return None
    cfg = agent_settings.load()
    temp, tokens = agent_settings.params(task)
    if temperature is not None:
        temp = float(temperature)
    if max_tokens is not None:
        tokens = int(max_tokens)

    if agent_settings.budget_left() <= 0:
        return None

    key = hashlib.sha1(f"{task}|{temp}|{tokens}|{system}|{user}".encode("utf-8")).hexdigest()
    cached = agent_settings.cache_get(key)
    if cached is not None:
        return cached

    started = time.monotonic()
    try:
        resp = httpx.post(
            f"{BASE_URL}/v1/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={
                "model": model_for(task),
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temp,
                "max_tokens": tokens,
            },
            timeout=float(cfg["limits"]["timeout_s"]),
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:  # noqa: BLE001
        return None
    finally:
        agent_settings.record(task, int((time.monotonic() - started) * 1000))

    agent_settings.cache_set(key, text)
    return text
