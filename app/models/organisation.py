"""Simulated organisations and departments."""

from __future__ import annotations

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Organisation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "organisations"

    name: Mapped[str] = mapped_column(String(140), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    tagline: Mapped[str] = mapped_column(String(220), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    industry: Mapped[str] = mapped_column(String(100), default="Technology", nullable=False)
    size: Mapped[str] = mapped_column(String(60), default="11-50", nullable=False)
    career_track_slug: Mapped[str | None] = mapped_column(String(60))
    accent_color: Mapped[str] = mapped_column(String(20), default="#7C5CFC", nullable=False)

    departments = relationship("Department", back_populates="organisation", cascade="all, delete-orphan")


class Department(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "departments"

    organisation_id: Mapped[str] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    lead_name: Mapped[str | None] = mapped_column(String(140))

    organisation = relationship("Organisation", back_populates="departments")
