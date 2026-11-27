"""Consecutive failed-login tracking and temporary account lockout.

The counter lives in PostgreSQL (``login_attempts``), so a lockout applies to
every session, process and server restart, not just the browser that triggered
it. Five consecutive failures lock the email address for ten minutes.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import APIError
from app.models import LoginAttempt
from app.rules import as_utc


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _locked_error(until: datetime) -> APIError:
    remaining = max(1, math.ceil((until - _now()).total_seconds() / 60))
    message = (
        "Too many failed sign-in attempts. This account is temporarily locked. "
        f"Try again in {remaining} minute{'s' if remaining != 1 else ''} "
        f"(from {until.strftime('%H:%M')} UTC)."
    )
    return APIError(
        423,
        "account_locked",
        message,
        {
            "retry_after_seconds": max(0, int((until - _now()).total_seconds())),
            "locked_until": until.isoformat(),
            "max_attempts": settings.login_max_attempts,
        },
    )


def check_locked(db: Session, email: str) -> None:
    """Raise 423 while the email address is locked; clear an expired lock."""
    row = db.get(LoginAttempt, email)
    if row is None or row.locked_until is None:
        return
    until = as_utc(row.locked_until)
    if until > _now():
        raise _locked_error(until)
    # The 10 minutes have passed: login is available again.
    row.locked_until = None
    row.failed_count = 0
    db.flush()


def record_failure(db: Session, email: str) -> None:
    """Count a failed password and lock after the configured maximum.

    The counter is committed before the caller raises, because the request
    session is rolled back on error and a failed guess must still be recorded.
    """
    row = db.get(LoginAttempt, email)
    if row is None:
        row = LoginAttempt(email=email, failed_count=0)
        db.add(row)

    row.failed_count += 1
    row.last_failed_at = _now()
    until: datetime | None = None
    if row.failed_count >= settings.login_max_attempts:
        until = _now() + timedelta(minutes=settings.login_lockout_minutes)
        row.locked_until = until
    db.commit()

    if until is not None:
        raise _locked_error(until)


def clear_failures(db: Session, email: str) -> None:
    """A successful password resets the consecutive-failure counter."""
    row = db.get(LoginAttempt, email)
    if row is not None:
        db.delete(row)
        db.flush()
