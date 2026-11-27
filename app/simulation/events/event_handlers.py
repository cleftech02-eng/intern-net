"""Applies the persisted effects of a workplace event."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models import Project, WorkplaceEvent, ActivityLog
from app.simulation.events.event_rules import EventProposal


def apply_event(db: Session, programme_id: str, proposal: EventProposal) -> WorkplaceEvent:
    event = WorkplaceEvent(
        programme_id=programme_id,
        project_id=proposal.project_id,
        type=proposal.type,
        title=proposal.title,
        description=proposal.description,
        severity=proposal.severity,
        status="open",
        required_response=proposal.required_response,
        trigger_condition=proposal.trigger_condition,
        effects=proposal.effects,
    )
    db.add(event)

    project = db.get(Project, proposal.project_id) if proposal.project_id else None
    if project:
        shift = proposal.effects.get("deadline_shift_days")
        if shift and project.due_date:
            project.due_date = project.due_date + timedelta(days=shift)
        new_requirement = proposal.effects.get("add_requirement")
        if new_requirement:
            project.requirements = list(project.requirements or []) + [new_requirement]
        if proposal.effects.get("raise_priority"):
            project.stage = "execution"

    db.add(
        ActivityLog(
            programme_id=programme_id,
            project_id=proposal.project_id,
            actor_type="event",
            actor_name="Workplace",
            action=f"Event raised: {proposal.title}",
            detail=proposal.trigger_condition,
        )
    )
    db.flush()
    return event
