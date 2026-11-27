"""Internship cycle endpoints: /me, weekly tasks, tools and attempts."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models import TaskAttempt, User
from app.rules import as_utc, can_edit as edit_window_open
from app.schemas.internship import (
    AttemptIn,
    AttemptOut,
    MeOut,
    TasksOut,
    ToolOut,
)
from app.services import internship_service

router = APIRouter(prefix="/internship", tags=["internship"])


def _attempt_out(attempt: TaskAttempt) -> AttemptOut:
    window_open = (
        attempt.score is None
        and not attempt.withdrawn
        and edit_window_open(attempt.submitted_at, datetime.now(timezone.utc))
    )
    return AttemptOut(
        id=attempt.id,
        attempt_no=attempt.attempt_no,
        submitted_at=as_utc(attempt.submitted_at),
        edit_until=as_utc(attempt.edit_until),
        withdrawn=attempt.withdrawn,
        score=attempt.score,
        feedback=attempt.feedback,
        reviewed_by=attempt.reviewed_by,
        late=attempt.late,
        can_edit=window_open,
        can_withdraw=window_open,
    )


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Signed-in student, reliability rating and certificate status."""
    return internship_service.me_payload(db, user)


@router.get("/tasks", response_model=TasksOut)
def list_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Weekly tasks with open/locked decided by the server, never the browser."""
    return internship_service.tasks_payload(db, user)


@router.get("/tools", response_model=list[ToolOut])
def list_tools(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return internship_service.tools_payload(db, user)


@router.post("/tasks/{task_id}/attempts", response_model=AttemptOut, status_code=201)
def submit_attempt(
    task_id: str,
    payload: AttemptIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttemptOut:
    attempt = internship_service.submit_attempt(db, user, task_id, payload)
    return _attempt_out(attempt)


@router.patch("/attempts/{attempt_id}", response_model=AttemptOut)
def edit_attempt(
    attempt_id: str,
    payload: AttemptIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttemptOut:
    attempt = internship_service.edit_attempt(db, user, attempt_id, payload)
    return _attempt_out(attempt)


@router.post("/attempts/{attempt_id}/withdraw", response_model=AttemptOut)
def withdraw_attempt(
    attempt_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttemptOut:
    attempt = internship_service.withdraw_attempt(db, user, attempt_id)
    return _attempt_out(attempt)


@router.post("/attempts/{attempt_id}/review", response_model=AttemptOut)
def send_for_review(
    attempt_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttemptOut:
    attempt = internship_service.send_for_review(db, user, attempt_id)
    return _attempt_out(attempt)
