"""User and onboarding schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class UserOut(ORMModel):
    id: str
    email: str
    full_name: str
    role: str
    headline: str | None = None
    bio: str | None = None
    location: str | None = None
    avatar_url: str | None = None
    career_track_id: str | None = None
    experience_level: str
    professional_interests: list
    skills: list
    learning_objectives: str | None = None
    preferred_duration_months: int
    collaboration_preference: str
    onboarding_completed: bool
    email_verified: bool
    created_at: datetime


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    headline: str | None = Field(default=None, max_length=180)
    bio: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    experience_level: str | None = None
    skills: list[str] | None = None
    professional_interests: list[str] | None = None
    learning_objectives: str | None = None
    preferred_duration_months: int | None = Field(default=None, ge=1, le=24)
    collaboration_preference: str | None = None


class OnboardingIn(BaseModel):
    career_track_slug: str
    experience_level: str = "beginner"
    headline: str | None = Field(default=None, max_length=180)
    skills: list[str] = Field(default_factory=list)
    professional_interests: list[str] = Field(default_factory=list)
    learning_objectives: str | None = None
    duration_months: int = Field(default=6, ge=1, le=24)
    collaboration_preference: str = "hybrid"
    start_project: bool = True
