"""轻量安全层：API Key + 每 IP 限流（进程内）+ CORS 白名单。

默认关闭，靠环境变量开启：
- SQLBOX_API_KEY=xxx           必填请求头 X-API-Key
- SQLBOX_RATE_LIMIT=10         每 IP 每分钟次数（0 = 关闭）
- SQLBOX_CORS_ORIGINS=...      逗号分隔，默认本地 8501
"""
from __future__ import annotations

import hmac
import os
import threading
import time
from collections import deque

_lock = threading.Lock()
_hits: dict[str, deque[float]] = {}


def api_key() -> str:
    return os.getenv("SQLBOX_API_KEY", "").strip()


def rate_limit() -> int:
    try:
        return int(os.getenv("SQLBOX_RATE_LIMIT", "0"))
    except ValueError:
        return 0


def origins() -> list[str]:
    raw = os.getenv("SQLBOX_CORS_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501")
    return [item.strip() for item in raw.split(",") if item.strip()]


def check_key(provided: str | None) -> bool:
    key = api_key()
    if not key:
        return True
    if not provided:
        return False
    return hmac.compare_digest(provided, key)


def allow(ip: str) -> bool:
    limit = rate_limit()
    if limit <= 0:
        return True
    now = time.time()
    with _lock:
        if len(_hits) > 2000:
            for stale in [k for k, v in _hits.items() if not v or now - v[-1] > 120]:
                _hits.pop(stale, None)
        bucket = _hits.setdefault(ip, deque())
        while bucket and now - bucket[0] >= 60:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


def reset() -> None:
    with _lock:
        _hits.clear()


def status() -> dict:
    return {"auth": bool(api_key()), "rate_limit": rate_limit(), "cors": origins()}
