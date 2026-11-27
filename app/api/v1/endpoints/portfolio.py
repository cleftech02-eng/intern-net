"""Portfolio builder, visibility and a public share view."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import Conflict, NotFound
from app.database.connection import get_db
from app.models import PerformanceRecord, PortfolioEntry, Programme, Project, User
from app.schemas.growth import PortfolioEntryOut, PortfolioEntryUpdate
from app.services.portfolio_service import create_entry_for_project

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("", response_model=list[PortfolioEntryOut])
def my_portfolio(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[PortfolioEntry]:
    return list(
        db.scalars(
            select(PortfolioEntry)
            .where(PortfolioEntry.user_id == user.id)
            .order_by(PortfolioEntry.created_at.desc())
        ).all()
    )


@router.post("/entries", status_code=201, response_model=PortfolioEntryOut)
def add_entry(
    payload: dict,
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> PortfolioEntry:
    project = db.get(Project, payload.get("project_id", ""))
    if not project or project.programme_id != programme.id:
        raise NotFound("Project")
    if project.status != "completed":
        raise Conflict("Only completed projects can become portfolio entries.")
    performance = db.scalar(
        select(PerformanceRecord)
        .where(PerformanceRecord.user_id == user.id, PerformanceRecord.project_id == project.id)
        .order_by(PerformanceRecord.created_at.desc())
        .limit(1)
    )
    entry = create_entry_for_project(db, user.id, programme, project, performance)
    db.flush()
    return entry


@router.patch("/entries/{entry_id}", response_model=PortfolioEntryOut)
def update_entry(
    entry_id: str,
    payload: PortfolioEntryUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PortfolioEntry:
    entry = db.get(PortfolioEntry, entry_id)
    if not entry or entry.user_id != user.id:
        raise NotFound("Portfolio entry")
    data = payload.model_dump(exclude_unset=True)
    if "visibility" in data and data["visibility"] not in ("public", "private"):
        raise Conflict("Visibility must be public or private.")
    for field, value in data.items():
        setattr(entry, field, value)
    db.flush()
    return entry


@router.get("/public/{slug}")
def public_entry(slug: str, db: Session = Depends(get_db)) -> dict:
    entry = db.scalar(select(PortfolioEntry).where(PortfolioEntry.slug == slug))
    if not entry or entry.visibility != "public":
        raise NotFound("Public portfolio entry")
    owner = db.get(User, entry.user_id)
    return {
        "title": entry.title,
        "description": entry.description,
        "role": entry.role,
        "skills": entry.skills,
        "deliverables": entry.deliverables,
        "contribution_summary": entry.contribution_summary,
        "duration_label": entry.duration_label,
        "assessment_score": entry.assessment_score,
        "verified": entry.verified,
        "owner_name": owner.full_name if owner else "Intern-Net candidate",
        "disclaimer": (
            "Work shown was completed in the Intern-Net simulated workplace and verified against "
            "recorded deliverables. It is not an employer reference."
        ),
    }


@router.get("/entries/{entry_id}/export")
def export_entry(
    entry_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    entry = db.get(PortfolioEntry, entry_id)
    if not entry or entry.user_id != user.id:
        raise NotFound("Portfolio entry")
    lines = [
        f"# {entry.title}",
        "",
        f"**Role:** {entry.role}",
        f"**Duration:** {entry.duration_label or 'Not recorded'}",
        f"**Verified:** {'Yes' if entry.verified else 'No'}",
        "",
        entry.description,
        "",
        "## Contribution",
        entry.contribution_summary,
        "",
        "## Skills",
        ", ".join(entry.skills or []),
        "",
        "## Deliverables",
        "\n".join(f"- {item}" for item in entry.deliverables or []),
        "",
        "_Verified experience gained through the Intern-Net simulated workplace._",
    ]
    return {"markdown": "\n".join(lines)}
