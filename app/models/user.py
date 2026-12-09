"""User accounts, credentials and candidate profile data."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(24), default="candidate", nullable=False)
    # Google's stable account id, set the first time the address signs in with
    # Google. Unique so two accounts cannot claim the same Google identity.
    google_id: Mapped[str | None] = mapped_column(String(128), unique=True, index=True)

    headline: Mapped[str | None] = mapped_column(String(180))
    bio: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(120))
    avatar_url: Mapped[str | None] = mapped_column(String(500))

    career_track_id: Mapped[str | None] = mapped_column(ForeignKey("career_tracks.id", ondelete="SET NULL"))
    experience_level: Mapped[str] = mapped_column(String(24), default="beginner", nullable=False)
    professional_interests: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    learning_objectives: Mapped[str | None] = mapped_column(Text)
    preferred_duration_months: Mapped[int] = mapped_column(default=6, nullable=False)
    collaboration_preference: Mapped[str] = mapped_column(String(24), default="hybrid", nullable=False)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    password_reset_token: Mapped[str | None] = mapped_column(String(120))
    password_reset_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    career_track = relationship("CareerTrack", lazy="joined")
    programmes = relationship("Programme", back_populates="user", cascade="all, delete-orphan")

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"
