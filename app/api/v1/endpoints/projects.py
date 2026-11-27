"""Project endpoints backed by programme ownership checks."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import Forbidden, NotFound
from app.database.connection import get_db
from app.models import (
    ManagerDecision,
    Programme,
    Project,
    Task,
    Team,
    TeamMember,
    User,
    WorkplaceEvent,
)
from app.schemas.work import ProjectOut, TaskOut
from app.services.project_service import create_project

router = APIRouter(prefix="/projects", tags=["projects"])


def _project_for_programme(db: Session, programme: Programme, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if not project or project.programme_id != programme.id:
        raise NotFound("Project")
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(
    programme: Programme = Depends(get_current_programme), db: Session = Depends(get_db)
) -> list[Project]:
    return list(
        db.scalars(
            select(Project).where(Project.programme_id == programme.id).order_by(Project.created_at.desc())
        ).all()
    )


@router.get("/{project_id}")
def project_detail(
    project_id: str,
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    project = _project_for_programme(db, programme, project_id)
    tasks = db.scalars(select(Task).where(Task.project_id == project.id)).all()
    events = db.scalars(
        select(WorkplaceEvent).where(WorkplaceEvent.project_id == project.id).order_by(WorkplaceEvent.created_at.desc())
    ).all()
    decisions = db.scalars(
        select(ManagerDecision)
        .where(ManagerDecision.project_id == project.id)
        .order_by(ManagerDecision.created_at.desc())
        .limit(20)
    ).all()
    team = db.get(Team, project.team_id) if project.team_id else None
    members = db.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all() if team else []
    return {
        "project": ProjectOut.model_validate(project),
        "tasks": [TaskOut.model_validate(t) for t in tasks],
        "events": [
            {
                "id": e.id,
                "type": e.type,
                "title": e.title,
                "description": e.description,
                "severity": e.severity,
                "status": e.status,
                "required_response": e.required_response,
            }
            for e in events
        ],
        "decisions": [
            {"id": d.id, "rule": d.rule, "kind": d.kind, "rationale": d.rationale, "created_at": d.created_at}
            for d in decisions
        ],
        "team": {
            "id": team.id,
            "name": team.name,
            "members": [
                {"id": m.id, "display_name": m.display_name, "role_title": m.role_title, "is_lead": m.is_lead}
                for m in members
            ],
        }
        if team
        else None,
    }


@router.post("", status_code=201)
def new_project(
    payload: dict | None = None,
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    difficulty = (payload or {}).get("difficulty")
    if difficulty and difficulty not in ("beginner", "intermediate", "advanced"):
        raise Forbidden("Invalid difficulty.")
    project = create_project(db, programme, user)
    if not project:
        raise NotFound("Available project template")
    db.flush()
    return {"id": project.id, "title": project.title}


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: str,
    payload: dict,
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> Project:
    project = _project_for_programme(db, programme, project_id)
    if "stage" in payload and isinstance(payload["stage"], str):
        project.stage = payload["stage"][:40]
    db.flush()
    return project
