"""Teams, messaging and notifications."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class TeamMemberOut(ORMModel):
    id: str
    display_name: str
    role_title: str
    is_lead: bool
    contribution_score: float
    user_id: str | None
    agent_id: str | None


class TeamOut(ORMModel):
    id: str
    programme_id: str
    name: str
    mission: str
    collaboration_mode: str
    invite_code: str
    is_active: bool
    members: list[TeamMemberOut] = []


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    mission: str = Field(default="", max_length=400)
    collaboration_mode: str = "hybrid"


class TeamJoinIn(BaseModel):
    invite_code: str = Field(min_length=4, max_length=20)


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    channel: str = "team"


class MessageOut(ORMModel):
    id: str
    channel: str
    sender_name: str
    sender_role: str
    sender_user_id: str | None
    sender_agent_id: str | None
    body: str
    created_at: datetime


class NotificationOut(ORMModel):
    id: str
    title: str
    message: str
    type: str
    link: str | None
    is_read: bool
    created_at: datetime
