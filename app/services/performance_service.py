"""Builds performance records strictly from persisted evidence."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import PerformanceRecord, Project, Review, Submission, Task, TaskComment, User
from app.simulation.manager.performance_monitor import WorkMetrics, compute_scores


def gather_metrics(db: Session, programme, project, user: User) -> WorkMetrics:
    tasks = db.scalars(select(Task).where(Task.project_id == project.id)).all()
    user_tasks = [t for t in tasks if t.assignee_user_id == user.id]
    completed = [t for t in user_tasks if t.status == "completed"]

    on_time = 0
    late = 0
    for task in completed:
        if task.due_date and task.completed_at:
            if task.completed_at.date() <= task.due_date:
                on_time += 1
            else:
                late += 1

    submissions = db.scalars(
        select(Submission).join(Task, Task.id == Submission.task_id).where(
            Task.project_id == project.id, Submission.user_id == user.id
        )
    ).all()
    submission_ids = [s.id for s in submissions]
    reviews = (
        db.scalars(select(Review).where(Review.submission_id.in_(submission_ids))).all()
        if submission_ids
        else []
    )
    review_scores = [r.score for r in reviews]
    revisions = sum(1 for s in submissions if s.status == "revision_required")
    comments = db.scalar(
        select(func.count(TaskComment.id))
        .join(Task, Task.id == TaskComment.task_id)
        .where(Task.project_id == project.id, TaskComment.author_user_id == user.id)
    ) or 0

    projects_completed = db.scalar(
        select(func.count(Project.id)).where(
            Project.programme_id == programme.id, Project.status == "completed"
        )
    ) or 0
    programme_projects = db.scalar(select(func.count(Project.id)).where(Project.programme_id == programme.id)) or 0

    metrics = WorkMetrics(
        completed_tasks=len(completed),
        total_tasks=len(user_tasks),
        on_time_completions=on_time,
        late_completions=late,
        revisions=revisions,
        submissions=len(submissions),
        average_review_score=sum(review_scores) / len(review_scores) if review_scores else 0.0,
        comments_written=int(comments),
        team_projects=programme_projects,
        projects_completed=int(projects_completed),
    )
    metrics.evidence.append(f"Assessed on project '{project.title}' ({project.difficulty}).")
    if reviews:
        metrics.evidence.append(f"{len(reviews)} review(s) on record for this project.")
    return metrics


def weights_for(programme) -> dict[str, int]:
    criteria = programme.career_track.assessment_criteria if programme.career_track else []
    weights: dict[str, int] = {}
    for item in criteria or []:
        if isinstance(item, dict) and item.get("category") and item.get("weight"):
            weights[item["category"]] = int(item["weight"])
    return weights


def record_project_performance(db: Session, programme, project, user: User) -> PerformanceRecord:
    metrics = gather_metrics(db, programme, project, user)
    result = compute_scores(metrics, weights_for(programme) or None)

    record = PerformanceRecord(
        user_id=user.id,
        programme_id=programme.id,
        project_id=project.id,
        overall_score=result["overall_score"],
        category_scores=result["category_scores"],
        strengths=result["strengths"],
        improvements=result["improvements"],
        evidence=result["evidence"],
        status="provisional",
        summary=(
            f"Project assessment for '{project.title}'. Scores are derived from task completion, "
            "submission reviews and collaboration activity recorded in Intern-Net."
        ),
    )
    db.add(record)
    db.flush()
    return record


def latest_score(db: Session, user_id: str) -> float:
    value = db.scalar(
        select(PerformanceRecord.overall_score)
        .where(PerformanceRecord.user_id == user_id)
        .order_by(PerformanceRecord.created_at.desc())
        .limit(1)
    )
    return float(value) if value is not None else 0.0
