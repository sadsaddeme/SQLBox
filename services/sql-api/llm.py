"""DeepSeek 适配器：可选。没有 key 时所有函数返回 None，调用方走规则降级。"""
from __future__ import annotations

import os

import httpx

BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()


def enabled() -> bool:
    return bool(API_KEY)


def complete(system: str, user: str, temperature: float = 0.3, max_tokens: int = 400) -> str | None:
    """返回模型文本；失败一律返回 None（绝不抛异常打断判题）。"""
    if not enabled():
        return None
    try:
        resp = httpx.post(
            f"{BASE_URL}/v1/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:  # noqa: BLE001
        return None
