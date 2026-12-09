"""Persisted authentication security records.

Everything here survives restarts and is shared by every worker:

* ``LoginAttempt`` keeps the failed-password counter and the lockout window,
  keyed by email so lockout applies even before an account exists.
* ``Invitation`` tracks the lifecycle of an email invitation.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class LoginAttempt(Base):
    """Consecutive failed sign-ins per email address, with a lockout window."""

    __tablename__ = "login_attempts"

    email: Mapped[str] = mapped_column(String(255), primary_key=True)
    failed_count: Mapped[int] = mapped_column(default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class RateLimitCounter(Base):
    """One fixed-window request counter, shared by every process and restart.

    ``window_start`` is an epoch second, so the comparison is exact on every
    database and needs no time-zone handling.
    """

    __tablename__ = "rate_limit_counters"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    hits: Mapped[int] = mapped_column(default=0, nullable=False)


class Invitation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """An emailed invitation with a single-use token and an explicit status."""

    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint(
            "status in ('pending', 'accepted', 'expired', 'revoked')",
            name="invitation_status_values",
        ),
        CheckConstraint("role in ('candidate', 'admin')", name="invitation_role_values"),
    )

    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    invited_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    role: Mapped[str] = mapped_column(String(24), default="candidate", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
