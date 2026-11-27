"""Task endpoints: list, update, comment, submit and review."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import Conflict, NotFound, ValidationFailed
from app.database.connection import get_db
from app.models import Programme, Project, Submission, Task, TaskComment
from app.schemas.work import (
    CommentIn,
    CommentOut,
    ProjectOut,
    ReviewIn,
    SubmissionIn,
    SubmissionOut,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)
from app.services.notification_service import log_activity, notify
from app.simulation.orchestration.simulation_controller import review_task

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _task(db: Session, programme: Programme, task_id: str) -> Task:
    task = db.get(Task, task_id)
    if not task:
        raise NotFound("Task")
    project = db.get(Project, task.project_id)
    if not project or project.programme_id != programme.id:
        raise NotFound("Task")
    return task


@router.get("", response_model=list[TaskOut])
def list_tasks(
    project_id: str | None = None,
    status: str | None = None,
    mine: bool = False,
    user=Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> list[Task]:
    project_ids = [
        p.id for p in db.scalars(select(Project).where(Project.programme_id == programme.id)).all()
    ]
    if not project_ids:
        return []
    query = select(Task).where(Task.project_id.in_(project_ids))
    if project_id:
        if project_id not in project_ids:
            raise NotFound("Project")
        query = query.where(Task.project_id == project_id)
    if status:
        query = query.where(Task.status == status)
    if mine:
        query = query.where(Task.assignee_user_id == user.id)
    return list(
        db.scalars(query.order_by(Task.due_date.asc().nulls_last(), Task.created_at.desc())).all()
    )


@router.get("/{task_id}")
def task_detail(
    task_id: str,
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    task = _task(db, programme, task_id)
    comments = db.scalars(
        select(TaskComment).where(TaskComment.task_id == task.id).order_by(TaskComment.created_at.asc())
    ).all()
    submissions = db.scalars(
        select(Submission).where(Submission.task_id == task.id).order_by(Submission.submitted_at.desc())
    ).all()
    project = db.get(Project, task.project_id)
    return {
        "task": TaskOut.model_validate(task),
        "project": {"id": project.id, "title": project.title, "difficulty": project.difficulty},
        "comments": [CommentOut.model_validate(c) for c in comments],
        "submissions": [SubmissionOut.model_validate(s) for s in submissions],
        "can_submit": task.assignee_user_id is not None and task.status in (
            "assigned",
            "in_progress",
            "revision_required",
        ),
    }


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: str,
    payload: TaskUpdate,
    user=Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> Task:
    task = _task(db, programme, task_id)
    data = payload.model_dump(exclude_unset=True)
    allowed_status = {
        "pending",
        "assigned",
        "in_progress",
        "under_review",
        "revision_required",
        "completed",
        "blocked",
    }
    if "status" in data and data["status"] not in allowed_status:
        raise ValidationFailed("Unknown task status.")
    if data.get("status") == "completed":
        raise ValidationFailed("Tasks are completed through review, not by status change.")
    for field, value in data.items():
        setattr(task, field, value)
    if data.get("status") and data["status"] != "blocked":
        task.blocked_reason = None
    log_activity(
        db,
        programme.id,
        actor_type="user",
        actor_name=user.full_name,
        action=f"Updated '{task.title}'",
        detail=", ".join(f"{k}={v}" for k, v in data.items()),
        project_id=task.project_id,
    )
    db.flush()
    return task


@router.post("/{task_id}/comments", response_model=CommentOut)
def add_comment(
    task_id: str,
    payload: CommentIn,
    user=Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> TaskComment:
    task = _task(db, programme, task_id)
    comment = TaskComment(
        task_id=task.id,
        author_user_id=user.id,
        author_name=user.full_name,
        body=payload.body,
    )
    db.add(comment)
    db.flush()
    return comment


@router.post("/{task_id}/submit", response_model=SubmissionOut)
def submit_task(
    task_id: str,
    payload: SubmissionIn,
    user=Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> Submission:
    task = _task(db, programme, task_id)
    if task.assignee_user_id != user.id:
        raise Conflict("Only the assignee can submit this task.")
    if task.status not in ("assigned", "in_progress", "revision_required", "blocked"):
        raise Conflict(f"This task cannot be submitted while it is {task.status.replace('_', ' ')}.")

    submission = Submission(
        task_id=task.id,
        user_id=user.id,
        submitted_by_name=user.full_name,
        summary=payload.summary,
        deliverable_url=payload.deliverable_url,
        content=payload.content,
        status="submitted",
    )
    db.add(submission)
    task.status = "under_review"
    task.blocked_reason = None
    log_activity(
        db,
        programme.id,
        actor_type="user",
        actor_name=user.full_name,
        action=f"Submitted '{task.title}'",
        detail=payload.summary[:200],
        project_id=task.project_id,
    )
    db.flush()
    return submission


@router.post("/{task_id}/review")
def request_review(
    task_id: str,
    user=Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    task = _task(db, programme, task_id)
    if task.status != "under_review":
        raise Conflict("This task is not waiting for review.")
    review = review_task(db, task, programme, user)
    if not review:
        raise Conflict("There is no pending submission to review.")
    db.flush()
    return {
        "decision": review.decision,
        "score": review.score,
        "feedback": review.feedback,
        "criteria": review.criteria,
        "task_status": task.status,
    }
