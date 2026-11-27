"""Turns verified project work into portfolio entries."""

from __future__ import annotations

import re
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PerformanceRecord, PortfolioEntry, Project, VerificationRecord


def slugify(value: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:70]
    return f"{base}-{uuid.uuid4().hex[:6]}"


def create_entry_for_project(
    db: Session,
    user_id: str,
    programme,
    project: Project,
    performance: PerformanceRecord | None,
) -> PortfolioEntry:
    existing = db.scalar(
        select(PortfolioEntry).where(
            PortfolioEntry.user_id == user_id, PortfolioEntry.project_id == project.id
        )
    )
    if existing:
        return existing

    score = performance.overall_score if performance else None
    verified = project.status == "completed" and score is not None and score >= 70
    duration_label = ""
    if project.start_date and project.due_date:
        days = (project.due_date - project.start_date).days
        duration_label = f"{max(days, 1)} days"

    entry = PortfolioEntry(
        user_id=user_id,
        project_id=project.id,
        programme_id=programme.id,
        slug=slugify(project.title),
        title=project.title,
        description=project.brief,
        role="Project contributor",
        skills=list(project.skills or []),
        deliverables=list(project.deliverables or []),
        contribution_summary=(
            f"Delivered the assigned scope of '{project.title}' in a simulated workplace team, "
            "with work reviewed against the project rubric."
        ),
        duration_label=duration_label,
        assessment_score=score,
        verified=verified,
        visibility="private",
    )
    db.add(entry)
    db.flush()

    if verified:
        evidence = {"project_status": project.status, "assessment_score": score}
        for category, reference in (
            ("participation", "Verified participation in the simulated workplace"),
            ("project_completion", f"Completed all project tasks for {project.title}"),
            ("competency_assessment", "Manager assessment recorded against the rubric"),
            ("team_contribution", "Team contributions recorded in the activity log"),
        ):
            db.add(
                VerificationRecord(
                    user_id=user_id,
                    project_id=project.id,
                    portfolio_entry_id=entry.id,
                    category=category,
                    reference=reference,
                    evidence=evidence,
                )
            )

    return entry
