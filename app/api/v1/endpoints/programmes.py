"""Programme lifecycle endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import NotFound, ValidationFailed
from app.database.connection import get_db
from app.models import CareerTrack, Programme, Project, User
from app.schemas.catalog import ProgrammeOut, ProgrammeUpdate
from app.services.programme_service import create_programme
from app.services.project_service import create_project

router = APIRouter(prefix="/programmes", tags=["programmes"])


@router.get("", response_model=list[ProgrammeOut])
def list_programmes(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Programme]:
    return list(
        db.scalars(
            select(Programme).where(Programme.user_id == user.id).order_by(Programme.created_at.desc())
        ).all()
    )


@router.get("/current", response_model=ProgrammeOut)
def current(
    programme: Programme = Depends(get_current_programme), db: Session = Depends(get_db)
) -> Programme:
    return programme


@router.patch("/current", response_model=ProgrammeOut)
def update_current(
    payload: ProgrammeUpdate,
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> Programme:
    data = payload.model_dump(exclude_unset=True)
    if "duration_months" in data and data["duration_months"]:
        programme.duration_months = data["duration_months"]
        from datetime import timedelta

        programme.ends_at = programme.started_at + timedelta(days=programme.duration_months * 30)
    if data.get("collaboration_mode"):
        programme.collaboration_mode = data["collaboration_mode"]
    if data.get("status") in ("active", "paused"):
        programme.status = data["status"]
    db.flush()
    return programme


@router.post("/current/next-project")
def next_project(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    project = create_project(db, programme, user)
    if not project:
        raise ValidationFailed("There are no further projects available for this career path yet.")
    db.flush()
    return {"project_id": project.id, "title": project.title}


@router.post("", status_code=201, response_model=ProgrammeOut)
def start_programme(
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Programme:
    slug = payload.get("career_track_slug")
    track = db.scalar(select(CareerTrack).where(CareerTrack.slug == slug))
    if not track:
        raise ValidationFailed("Unknown career track.")
    existing = db.scalar(
        select(Programme).where(Programme.user_id == user.id, Programme.status == "active")
    )
    if existing:
        raise ValidationFailed("You already have an active programme.")
    programme = create_programme(
        db,
        user,
        career_track=track,
        duration_months=int(payload.get("duration_months", 6)),
        collaboration_mode=payload.get("collaboration_mode", "hybrid"),
    )
    db.flush()
    return programme


@router.get("/current/projects", response_model=list[dict])
def programme_projects(
    programme: Programme = Depends(get_current_programme), db: Session = Depends(get_db)
) -> list[dict]:
    projects = db.scalars(
        select(Project).where(Project.programme_id == programme.id).order_by(Project.created_at.desc())
    ).all()
    return [
        {
            "id": project.id,
            "title": project.title,
            "difficulty": project.difficulty,
            "status": project.status,
            "progress": project.progress,
            "due_date": project.due_date,
        }
        for project in projects
    ]
