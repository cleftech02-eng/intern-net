"""Internship and invite-code request/response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class InviteSignupIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    track: str = Field(min_length=2, max_length=60)
    invite_code: str = Field(min_length=3, max_length=32)


class EmailIn(BaseModel):
    email: EmailStr


class CodeVerifyIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)


class GoogleIn(BaseModel):
    id_token: str = Field(min_length=10)
    track: str | None = None
    invite_code: str | None = None


class DeliverableIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    type: str = Field(default="file", max_length=16)
    value: str = Field(default="", max_length=4000)


class AttemptIn(BaseModel):
    summary: str = Field(default="", max_length=4000)
    deliverables: list[DeliverableIn] = Field(default_factory=list)


class AttemptOut(BaseModel):
    id: str
    attempt_no: int
    submitted_at: datetime
    edit_until: datetime
    withdrawn: bool
    score: int | None = None
    feedback: str | None = None
    reviewed_by: str | None = None
    late: bool
    can_edit: bool
    can_withdraw: bool


class WeeklyTaskOut(BaseModel):
    id: str
    week_no: int
    title: str
    brief: str
    stars: int
    deliverables: list
    rubric: str
    locked: bool
    opens_at: datetime
    deadline: datetime
    attempts_used: int
    attempts_left: int
    best_score: int | None = None
    passed: bool


class TasksOut(BaseModel):
    current_week: int
    opens_at: datetime
    pass_mark: int
    tasks: list[WeeklyTaskOut]


class ToolOut(BaseModel):
    id: str
    name: str
    why: str
    url: str = ""


class MeOut(BaseModel):
    id: str
    full_name: str
    email: str
    track: str | None
    email_verified: bool
    reliability: int
    reliability_stars: float
    current_week: int
    passed_weeks: int
    certificate_ok: bool
