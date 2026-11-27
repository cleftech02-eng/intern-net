"""User notifications."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.exceptions import NotFound
from app.database.connection import get_db
from app.models import Notification, User
from app.schemas.social import NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Notification]:
    query = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        query = query.where(Notification.is_read.is_(False))
    return list(db.scalars(query.order_by(Notification.created_at.desc()).limit(100)).all())


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Notification:
    notification = db.get(Notification, notification_id)
    if not notification or notification.user_id != user.id:
        raise NotFound("Notification")
    notification.is_read = True
    db.flush()
    return notification


@router.post("/read-all")
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    db.execute(
        update(Notification).where(Notification.user_id == user.id).values(is_read=True)
    )
    db.flush()
    return {"message": "All notifications marked as read."}
