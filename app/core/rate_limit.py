"""A persistent fixed-window rate limiter for sensitive endpoints.

The counters live in the database, so a limit set in one process also applies
to every other process, to the next request, and after a restart. Each hit is
one atomic ``UPDATE ... SET hits = hits + 1`` (or an ``INSERT`` when the window
is new), so two workers cannot both slip under the limit.

If the counter store itself fails, the request is allowed and a warning is
logged. A rate limiter must never be the reason a student cannot sign in.
"""

from __future__ import annotations

import logging
import time
from datetime import timedelta

from sqlalchemy import delete, update
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import APIError
from app.database.connection import SessionLocal
from app.models import RateLimitCounter

logger = logging.getLogger("internnet.rate_limit")

_WINDOW_SECONDS = 60
_MAX_REQUESTS = 12
# Old windows are useless. One delete every five minutes keeps the table small.
_CLEANUP_EVERY_SECONDS = 300
_KEEP_OLD_WINDOWS = timedelta(days=1)

_last_cleanup = 0.0


def _increment(key: str, window_start: int) -> int:
    """Add one hit and return the new count, atomically.

    UPDATE first: it locks the row in PostgreSQL, so competing requests queue
    and each one sees the count that the previous request wrote. A missing row
    means this is the first hit of the window; if two requests race there,
    one INSERT wins and the other retries the UPDATE.
    """
    with SessionLocal() as db:
        for _ in range(3):
            updated = db.execute(
                update(RateLimitCounter)
                .where(
                    RateLimitCounter.key == key,
                    RateLimitCounter.window_start == window_start,
                )
                .values(hits=RateLimitCounter.hits + 1)
                .returning(RateLimitCounter.hits)
            ).scalar_one_or_none()
            if updated is not None:
                db.commit()
                return int(updated)
            db.rollback()
            try:
                db.add(RateLimitCounter(key=key, window_start=window_start, hits=1))
                db.commit()
                return 1
            except IntegrityError:
                # Another process created the window between our two statements.
                db.rollback()
        raise RuntimeError("rate-limit counter update did not settle")


def _cleanup(now: float) -> None:
    global _last_cleanup
    if now - _last_cleanup < _CLEANUP_EVERY_SECONDS:
        return
    _last_cleanup = now
    cutoff = int(now - _KEEP_OLD_WINDOWS.total_seconds())
    try:
        with SessionLocal() as db:
            db.execute(delete(RateLimitCounter).where(RateLimitCounter.window_start < cutoff))
            db.commit()
    except Exception:  # cleanup is housekeeping; never fail a request for it
        logger.warning("Could not delete old rate-limit counters", exc_info=True)


def reset() -> None:
    """Delete every counter. Used by tests."""
    with SessionLocal() as db:
        db.execute(delete(RateLimitCounter))
        db.commit()


def enforce(key: str, max_requests: int = _MAX_REQUESTS, window: int = _WINDOW_SECONDS) -> None:
    """Count one hit for ``key``; raise 429 when the window is full."""
    now = time.time()
    window_start = int(now // window) * window

    try:
        hits = _increment(key, window_start)
    except Exception:
        logger.warning("Rate limiter unavailable; allowing %s", key, exc_info=True)
        return

    if hits > max_requests:
        raise APIError(429, "rate_limited", "Too many attempts. Please wait a minute and try again.")

    _cleanup(now)
