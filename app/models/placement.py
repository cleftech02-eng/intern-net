"""Companies, opportunities and applications for the placement hub."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class Company(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    industry: Mapped[str] = mapped_column(String(100), default="Technology", nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="Remote", nullable=False)
    website: Mapped[str | None] = mapped_column(String(200))
    logo_url: Mapped[str | None] = mapped_column(String(300))
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Opportunity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "opportunities"

    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    career_track_slug: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    seniority: Mapped[str] = mapped_column(String(40), default="Junior", nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="Remote", nullable=False)
    is_remote: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    required_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    requirements: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)


class Application(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "applications"

    opportunity_id: Mapped[str] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    portfolio_entry_id: Mapped[str | None] = mapped_column(ForeignKey("portfolio_entries.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(32), default="submitted", nullable=False)
    cover_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    consent_share_profile: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    stage_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
