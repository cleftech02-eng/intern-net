"""A small fixed-window rate limiter for sensitive endpoints.

Process-local and intentionally simple: enough to blunt credential stuffing in
this deployment shape. A multi-instance deployment should move this to Redis.
"""

from __future__ import annotations

import time
from collections import defaultdict

from app.core.exceptions import APIError

_WINDOW_SECONDS = 60
_MAX_REQUESTS = 12
_hits: dict[str, list[float]] = defaultdict(list)


def enforce(key: str, max_requests: int = _MAX_REQUESTS, window: int = _WINDOW_SECONDS) -> None:
    now = time.time()
    recent = [stamp for stamp in _hits[key] if now - stamp < window]
    _hits[key] = recent
    if len(recent) >= max_requests:
        raise APIError(429, "rate_limited", "Too many attempts. Please wait a minute and try again.")
    _hits[key].append(now)
