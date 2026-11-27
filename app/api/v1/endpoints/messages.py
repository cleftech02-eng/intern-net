"""Workplace messaging with a rule-based manager reply."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.database.connection import get_db
from app.models import Agent, Message, Programme, User
from app.schemas.social import MessageIn, MessageOut
from app.simulation.orchestration.message_bus import bus

router = APIRouter(prefix="/messages", tags=["messages"])

MANAGER_SLUG = "ada-manager"


def _manager_reply(body: str) -> str:
    """Deterministic, rule-based acknowledgement from the delivery manager."""
    text = body.lower()
    if any(word in text for word in ("block", "stuck", "cannot", "can't")):
        return "Understood. Log the blocker on the task and I will review it in the next management pass."
    if "deadline" in text or "late" in text or "time" in text:
        return "Thanks for flagging this early. Keep the task updated and I will reprioritise if the risk grows."
    if "review" in text or "feedback" in text:
        return "Submitted work is reviewed against the task requirements. You will see the decision on the task."
    if "help" in text or "clarif" in text:
        return "Send the specific question and the task it relates to; I will answer on the task thread."
    return "Noted. Keep the task record updated so the team has an accurate picture of progress."


@router.get("", response_model=list[MessageOut])
def list_messages(
    channel: str | None = None,
    programme: Programme = Depends(get_current_programme),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Message]:
    query = select(Message).where(Message.programme_id == programme.id)
    if channel:
        query = query.where(Message.channel == channel)
    query = query.where(
        or_(Message.recipient_user_id.is_(None), Message.recipient_user_id == user.id)
    )
    return list(db.scalars(query.order_by(Message.created_at.asc()).limit(200)).all())


@router.post("", status_code=201)
async def send_message(
    payload: MessageIn,
    programme: Programme = Depends(get_current_programme),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    message = Message(
        programme_id=programme.id,
        channel=payload.channel if payload.channel in ("team", "manager", "announcement") else "team",
        sender_user_id=user.id,
        sender_name=user.full_name,
        sender_role="Candidate",
        body=payload.body,
    )
    db.add(message)
    db.flush()

    reply = None
    if payload.channel == "manager":
        manager = db.scalar(select(Agent).where(Agent.slug == MANAGER_SLUG))
        reply = Message(
            programme_id=programme.id,
            channel="manager",
            sender_agent_id=manager.id if manager else None,
            sender_name=manager.name if manager else "Ada Okonkwo",
            sender_role="Delivery Manager",
            recipient_user_id=user.id,
            body=_manager_reply(payload.body),
        )
        db.add(reply)
        db.flush()

    db.commit()
    await bus.publish(
        programme.id,
        {
            "type": "message.created",
            "programme_id": programme.id,
            "sender": message.sender_name,
            "body": message.body,
        },
    )
    return {
        "message": MessageOut.model_validate(message),
        "reply": MessageOut.model_validate(reply) if reply else None,
    }
