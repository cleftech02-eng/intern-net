"""Project, task and submission schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ProjectOut(ORMModel):
    id: str
    programme_id: str
    team_id: str | None
    title: str
    brief: str
    career_track_slug: str
    difficulty: str
    status: str
    stage: str
    objectives: list
    requirements: list
    deliverables: list
    rubric: list
    skills: list
    start_date: date | None
    due_date: date | None
    progress: float
    manager_summary: str | None
    created_at: datetime


class TaskOut(ORMModel):
    id: str
    project_id: str
    title: str
    description: str
    assignee_user_id: str | None
    assignee_agent_id: str | None
    assignee_name: str | None
    created_by: str
    priority: str
    status: str
    start_date: date | None
    due_date: date | None
    estimated_hours: float
    requirements: list
    deliverables: list
    blocked_reason: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    project_id: str
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    priority: str = "medium"
    due_date: date | None = None
    estimated_hours: float = Field(default=4, ge=0.5, le=200)
    requirements: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    assignee_user_id: str | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    due_date: date | None = None
    estimated_hours: float | None = Field(default=None, ge=0.5, le=200)
    blocked_reason: str | None = None


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class CommentOut(ORMModel):
    id: str
    task_id: str
    author_name: str
    body: str
    created_at: datetime


class SubmissionIn(BaseModel):
    summary: str = Field(min_length=10, max_length=4000)
    deliverable_url: str | None = Field(default=None, max_length=500)
    content: str | None = Field(default=None, max_length=20000)


class ReviewIn(BaseModel):
    decision: str = "accepted"
    score: float = Field(default=80, ge=0, le=100)
    feedback: str = Field(default="", max_length=4000)


class SubmissionOut(ORMModel):
    id: str
    task_id: str
    submitted_by_name: str
    summary: str
    deliverable_url: str | None
    content: str | None
    status: str
    submitted_at: datetime
