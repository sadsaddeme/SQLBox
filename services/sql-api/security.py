"""轻量安全层：API Key + 每 IP 限流（进程内）。

默认关闭，靠环境变量开启：
- SQLBOX_API_KEY=xxx     必填请求头 X-API-Key
- SQLBOX_RATE_LIMIT=10   每 IP 每分钟次数（0 = 关闭）
"""
from __future__ import annotations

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


def check_key(provided: str | None) -> bool:
    key = api_key()
    if not key:
        return True
    return bool(provided) and provided == key


def allow(ip: str) -> bool:
    limit = rate_limit()
    if limit <= 0:
        return True
    now = time.time()
    with _lock:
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
    return {"auth": bool(api_key()), "rate_limit": rate_limit()}
