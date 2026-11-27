"""Career track and programme schemas."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CareerTrackOut(ORMModel):
    id: str
    slug: str
    name: str
    tagline: str
    description: str
    icon: str
    color: str
    skills: list
    tools: list
    levels: list
    objectives: list
    responsibilities: list
    assessment_criteria: list
    project_examples: list


class OrganisationOut(ORMModel):
    id: str
    name: str
    slug: str
    tagline: str
    description: str
    industry: str
    size: str
    accent_color: str


class ProgrammeCreate(BaseModel):
    career_track_slug: str
    duration_months: int = Field(default=6, ge=1, le=24)
    collaboration_mode: str = "hybrid"


class ProgrammeUpdate(BaseModel):
    duration_months: int | None = Field(default=None, ge=1, le=24)
    collaboration_mode: str | None = None
    status: str | None = None


class ProgrammeOut(ORMModel):
    id: str
    user_id: str
    career_track_id: str
    organisation_id: str | None
    title: str
    duration_months: int
    custom_duration_days: int | None
    collaboration_mode: str
    status: str
    stage: int
    stage_label: str
    progress: float
    started_at: date
    ends_at: date
    objectives: list
    summary: str | None
    career_track: CareerTrackOut | None = None
    organisation: OrganisationOut | None = None
