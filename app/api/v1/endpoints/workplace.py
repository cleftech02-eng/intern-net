"""Workplace view, activity feed and event responses."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import NotFound
from app.database.connection import get_db
from app.models import ActivityLog, Programme, User, WorkplaceEvent
from app.schemas.simulation import ActivityOut, EventOut
from app.services.notification_service import log_activity, notify
from app.services.workplace_service import workplace as workplace_view

router = APIRouter(prefix="/workplace", tags=["workplace"])


@router.get("")
def get_workplace(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    return workplace_view(db, user, programme)


@router.get("/activity", response_model=list[ActivityOut])
def activity(
    limit: int = 30,
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> list[ActivityLog]:
    return list(
        db.scalars(
            select(ActivityLog)
            .where(ActivityLog.programme_id == programme.id)
            .order_by(ActivityLog.created_at.desc())
            .limit(min(limit, 100))
        ).all()
    )


@router.get("/events", response_model=list[EventOut])
def events(
    programme: Programme = Depends(get_current_programme), db: Session = Depends(get_db)
) -> list[WorkplaceEvent]:
    return list(
        db.scalars(
            select(WorkplaceEvent)
            .where(WorkplaceEvent.programme_id == programme.id)
            .order_by(WorkplaceEvent.created_at.desc())
        ).all()
    )


@router.post("/events/{event_id}/resolve", response_model=EventOut)
def resolve_event(
    event_id: str,
    payload: dict | None = None,
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> WorkplaceEvent:
    event = db.get(WorkplaceEvent, event_id)
    if not event or event.programme_id != programme.id:
        raise NotFound("Event")
    if event.status == "resolved":
        return event
    event.status = "resolved"
    event.resolved_at = datetime.now(timezone.utc)
    response = (payload or {}).get("response", "").strip()
    if response:
        event.effects = {**event.effects, "response": response}
    log_activity(
        db,
        programme.id,
        actor_type="user",
        actor_name=user.full_name,
        action=f"Responded to '{event.title}'",
        detail=response or "Marked resolved",
        project_id=event.project_id,
    )
    notify(
        db,
        user.id,
        title="Event resolved",
        message=f"You resolved '{event.title}'.",
        type="event",
        link="/workplace",
    )
    db.flush()
    return event
