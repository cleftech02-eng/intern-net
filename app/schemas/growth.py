"""Performance, portfolio and placement schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class PerformanceOut(ORMModel):
    id: str
    programme_id: str
    project_id: str | None
    overall_score: float
    category_scores: dict
    strengths: list
    improvements: list
    evidence: list
    status: str
    summary: str
    created_at: datetime


class AppealIn(BaseModel):
    reason: str = Field(min_length=10, max_length=3000)


class PortfolioEntryOut(ORMModel):
    id: str
    slug: str
    title: str
    description: str
    role: str
    skills: list
    deliverables: list
    contribution_summary: str
    duration_label: str
    assessment_score: float | None
    verified: bool
    visibility: str
    created_at: datetime


class PortfolioEntryUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=4000)
    contribution_summary: str | None = Field(default=None, max_length=4000)
    visibility: str | None = None


class VerificationOut(ORMModel):
    id: str
    category: str
    reference: str
    evidence: dict
    verified_at: datetime


class CompanyOut(ORMModel):
    id: str
    name: str
    slug: str
    description: str
    industry: str
    location: str
    website: str | None
    is_verified: bool


class OpportunityOut(ORMModel):
    id: str
    company_id: str
    title: str
    description: str
    career_track_slug: str
    seniority: str
    location: str
    is_remote: bool
    required_skills: list
    requirements: list
    status: str


class ApplicationIn(BaseModel):
    opportunity_id: str
    cover_note: str = Field(default="", max_length=3000)
    portfolio_entry_id: str | None = None
    consent_share_profile: bool = True


class ApplicationOut(ORMModel):
    id: str
    opportunity_id: str
    status: str
    cover_note: str
    consent_share_profile: bool
    created_at: datetime
