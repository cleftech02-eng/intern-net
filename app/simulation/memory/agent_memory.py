"""Durable, small-scale memory for simulated colleagues."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AgentMemory


def remember(
    db: Session,
    agent_id: str,
    content: str,
    *,
    kind: str = "observation",
    project_id: str | None = None,
    importance: float = 0.5,
) -> AgentMemory:
    memory = AgentMemory(
        agent_id=agent_id,
        project_id=project_id,
        kind=kind,
        content=content,
        importance=importance,
    )
    db.add(memory)
    return memory


def recent_memories(db: Session, agent_id: str, limit: int = 5) -> list[AgentMemory]:
    return list(
        db.scalars(
            select(AgentMemory)
            .where(AgentMemory.agent_id == agent_id)
            .order_by(AgentMemory.created_at.desc())
            .limit(limit)
        ).all()
    )
