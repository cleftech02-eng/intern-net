"""Performance records and appeals, always tied to recorded evidence."""

from __future__ import annotations

from sqlalchemy import JSON, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PerformanceRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "performance_records"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    programme_id: Mapped[str] = mapped_column(ForeignKey("programmes.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    category_scores: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    strengths: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    improvements: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="provisional", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)


class Appeal(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "appeals"

    performance_record_id: Mapped[str] = mapped_column(
        ForeignKey("performance_records.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    resolution: Mapped[str | None] = mapped_column(Text)
