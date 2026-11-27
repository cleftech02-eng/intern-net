"""Career track catalogue: the five professional paths Intern-Net simulates."""

from __future__ import annotations

from sqlalchemy import JSON, Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CareerTrack(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "career_tracks"

    slug: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    tagline: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    icon: Mapped[str] = mapped_column(String(60), default="code", nullable=False)
    color: Mapped[str] = mapped_column(String(20), default="#7C5CFC", nullable=False)

    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tools: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    levels: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    objectives: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    responsibilities: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    assessment_criteria: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    project_examples: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
