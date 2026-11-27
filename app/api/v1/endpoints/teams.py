"""Team creation, membership and invitations."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import Conflict, NotFound
from app.database.connection import get_db
from app.models import Agent, Programme, Team, TeamMember, User
from app.schemas.social import TeamCreate, TeamJoinIn, TeamOut

router = APIRouter(prefix="/teams", tags=["teams"])


def _team_out(db: Session, team: Team) -> dict:
    members = db.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all()
    return {
        "id": team.id,
        "programme_id": team.programme_id,
        "name": team.name,
        "mission": team.mission,
        "collaboration_mode": team.collaboration_mode,
        "invite_code": team.invite_code,
        "is_active": team.is_active,
        "members": members,
    }


@router.get("", response_model=list[TeamOut])
def my_teams(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> list[dict]:
    teams = db.scalars(select(Team).where(Team.programme_id == programme.id)).all()
    return [_team_out(db, team) for team in teams]


@router.get("/{team_id}")
def team_detail(
    team_id: str,
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    team = db.get(Team, team_id)
    if not team:
        raise NotFound("Team")
    return _team_out(db, team)


@router.post("", response_model=TeamOut, status_code=201)
def create_team(
    payload: TeamCreate,
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    existing = db.scalar(select(Team).where(Team.programme_id == programme.id))
    if existing:
        raise Conflict("Your programme already has a team.")
    team = Team(
        programme_id=programme.id,
        organisation_id=programme.organisation_id,
        name=payload.name,
        mission=payload.mission,
        collaboration_mode=payload.collaboration_mode,
        invite_code="IN-" + secrets.token_hex(3).upper(),
    )
    db.add(team)
    db.flush()
    db.add(
        TeamMember(
            team_id=team.id,
            user_id=user.id,
            display_name=user.full_name,
            role_title="Candidate",
            is_lead=True,
        )
    )
    for agent in db.scalars(select(Agent).where(Agent.is_active.is_(True))).all():
        db.add(
            TeamMember(
                team_id=team.id,
                agent_id=agent.id,
                display_name=agent.name,
                role_title=agent.role_title,
                is_lead=agent.is_manager,
            )
        )
    db.flush()
    return _team_out(db, team)


@router.post("/join", response_model=TeamOut)
def join_team(
    payload: TeamJoinIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    team = db.scalar(select(Team).where(Team.invite_code == payload.invite_code.upper()))
    if not team:
        raise NotFound("Team with that invite code")
    existing = db.scalar(
        select(TeamMember).where(TeamMember.team_id == team.id, TeamMember.user_id == user.id)
    )
    if not existing:
        db.add(
            TeamMember(
                team_id=team.id,
                user_id=user.id,
                display_name=user.full_name,
                role_title="Candidate",
            )
        )
        db.flush()
    return _team_out(db, team)


@router.get("/{team_id}/members")
def team_members(
    team_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[dict]:
    team = db.get(Team, team_id)
    if not team:
        raise NotFound("Team")
    members = db.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all()
    return [
        {
            "id": m.id,
            "display_name": m.display_name,
            "role_title": m.role_title,
            "is_lead": m.is_lead,
            "contribution_score": m.contribution_score,
            "is_agent": m.agent_id is not None,
        }
        for m in members
    ]
