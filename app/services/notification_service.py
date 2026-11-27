"""Creates notifications and matching activity records."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import ActivityLog, Notification


def notify(
    db: Session,
    user_id: str,
    *,
    title: str,
    message: str,
    type: str = "general",
    link: str | None = None,
    task_id: str | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=type,
        link=link,
        related_task_id=task_id,
    )
    db.add(notification)
    return notification


def log_activity(
    db: Session,
    programme_id: str,
    *,
    actor_type: str,
    actor_name: str,
    action: str,
    detail: str = "",
    project_id: str | None = None,
) -> ActivityLog:
    entry = ActivityLog(
        programme_id=programme_id,
        project_id=project_id,
        actor_type=actor_type,
        actor_name=actor_name,
        action=action,
        detail=detail,
    )
    db.add(entry)
    return entry
