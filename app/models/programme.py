"""A user's enrolled programme and its simulation lifecycle."""

from __future__ import annotations

from datetime import date

from sqlalchemy import JSON, Date, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Programme(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "programmes"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    career_track_id: Mapped[str] = mapped_column(
        ForeignKey("career_tracks.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    organisation_id: Mapped[str | None] = mapped_column(ForeignKey("organisations.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    custom_duration_days: Mapped[int | None] = mapped_column(Integer)
    collaboration_mode: Mapped[str] = mapped_column(String(24), default="hybrid", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    stage: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    stage_label: Mapped[str] = mapped_column(String(80), default="Onboarding", nullable=False)
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    started_at: Mapped[date] = mapped_column(Date, nullable=False)
    ends_at: Mapped[date] = mapped_column(Date, nullable=False)
    objectives: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)

    user = relationship("User", back_populates="programmes")
    career_track = relationship("CareerTrack", lazy="joined")
    organisation = relationship("Organisation", lazy="joined")
