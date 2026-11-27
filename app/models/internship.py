"""Internship domain: cycles, weekly tasks, attempts, reliability and codes.

Maps to the tables in BloomSpace Build Guide v2, section 5.3. The weekly task
table is called ``internship_tasks`` because Intern-Net already has a workplace
``tasks`` table for the simulated project work.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, new_uuid, utcnow


class InviteCode(Base):
    """A cohort invite code with a seat count and an optional expiry."""

    __tablename__ = "invite_codes"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    max_uses: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    uses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VerificationCode(Base, UUIDPrimaryKeyMixin):
    """Only a hash of the emailed 6-digit code is stored."""

    __tablename__ = "verification_codes"

    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class InternshipCycle(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One active 3-month cycle per student, enforced by a partial index."""

    __tablename__ = "cycles"
    __table_args__ = (
        CheckConstraint("duration_months = 3", name="duration_three_months"),
        CheckConstraint("status in ('active', 'reset', 'complete')", name="status_values"),
        Index(
            "one_active_cycle_per_user",
            "user_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    duration_months: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    start_monday: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)


class InternshipTask(Base, TimestampMixin):
    """One weekly task per track, numbered 1 to 13."""

    __tablename__ = "internship_tasks"
    __table_args__ = (
        UniqueConstraint("track", "week_no", name="uq_internship_tasks_track_week"),
        CheckConstraint("week_no between 1 and 13", name="week_range"),
        CheckConstraint("stars between 1 and 5", name="star_range"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    track: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    week_no: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    brief: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stars: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    deliverables: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    rubric: Mapped[str] = mapped_column(Text, default="", nullable=False)


class TaskAttempt(Base, TimestampMixin):
    """Each submit is an attempt: at most three per task."""

    __tablename__ = "task_attempts"
    __table_args__ = (
        UniqueConstraint("user_id", "task_id", "attempt_no", name="uq_task_attempts_user_task_no"),
        CheckConstraint("attempt_no between 1 and 3", name="attempt_range"),
        CheckConstraint("score is null or (score between 0 and 100)", name="score_range"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    task_id: Mapped[str] = mapped_column(
        ForeignKey("internship_tasks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    edit_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    withdrawn: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    submission: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    score: Mapped[int | None] = mapped_column(Integer)
    feedback: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(String(16))
    late: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ReliabilityEvent(Base, UUIDPrimaryKeyMixin):
    """One row per rating change; the rating is replayed from these rows."""

    __tablename__ = "reliability_events"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Tool(Base, UUIDPrimaryKeyMixin):
    """Tools the student installs on their own computer, per track."""

    __tablename__ = "tools"

    track: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    why: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    url: Mapped[str] = mapped_column(String(400), default="", nullable=False)
