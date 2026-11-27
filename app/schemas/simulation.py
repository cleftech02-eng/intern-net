"""Simulation engine schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class AgentOut(ORMModel):
    id: str
    slug: str
    name: str
    role_title: str
    bio: str
    skills: list
    capacity: int
    workload: int
    reliability: float
    is_manager: bool


class DecisionOut(ORMModel):
    id: str
    rule: str
    kind: str
    rationale: str
    severity: str
    payload: dict
    status: str
    created_at: datetime


class EventOut(ORMModel):
    id: str
    type: str
    title: str
    description: str
    severity: str
    status: str
    required_response: str
    trigger_condition: str
    project_id: str | None
    effects: dict
    created_at: datetime
    resolved_at: datetime | None


class ActivityOut(ORMModel):
    id: str
    actor_type: str
    actor_name: str
    action: str
    detail: str
    project_id: str | None
    created_at: datetime


class ManagerStatusOut(BaseModel):
    manager_name: str
    role: str
    open_flags: int
    pending_reviews: int
    workload_alerts: int
    last_tick_at: datetime | None
    today_agenda: list[str]


class TickResultOut(BaseModel):
    programme_id: str
    decisions: list[DecisionOut]
    events: list[EventOut]
    agent_actions: list[str]
    broadcast_at: datetime
