"""Creates a programme, its organisation, team and first project."""

from __future__ import annotations

import secrets
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Agent, CareerTrack, Organisation, Programme, Team, TeamMember, User
from app.services.project_service import create_project


def _invite_code() -> str:
    return "IN-" + secrets.token_hex(3).upper()


def bootstrap_team(db: Session, programme: Programme, user: User) -> Team:
    team = db.scalar(select(Team).where(Team.programme_id == programme.id).limit(1))
    if team:
        return team

    team = Team(
        programme_id=programme.id,
        organisation_id=programme.organisation_id,
        name=f"{user.full_name.split(' ')[0]}'s Delivery Squad",
        mission="Ship the programme projects on time and to a professional standard.",
        collaboration_mode=programme.collaboration_mode,
        invite_code=_invite_code(),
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
    return team


def create_programme(
    db: Session,
    user: User,
    *,
    career_track: CareerTrack,
    duration_months: int,
    collaboration_mode: str,
    start_first_project: bool = True,
) -> Programme:
    organisation = db.scalar(
        select(Organisation).where(Organisation.career_track_slug == career_track.slug).limit(1)
    )
    today = date.today()
    programme = Programme(
        user_id=user.id,
        career_track_id=career_track.id,
        organisation_id=organisation.id if organisation else None,
        title=f"{career_track.name} Programme",
        duration_months=duration_months,
        collaboration_mode=collaboration_mode,
        status="active",
        stage=1,
        stage_label="Workplace onboarding",
        progress=0.0,
        started_at=today,
        ends_at=today + timedelta(days=duration_months * 30),
        objectives=list(career_track.objectives),
        summary=(
            f"A {duration_months}-month simulated {career_track.name} programme at "
            f"{organisation.name if organisation else 'Intern-Net Labs'}."
        ),
    )
    db.add(programme)
    db.flush()

    user.career_track_id = career_track.id
    user.preferred_duration_months = duration_months
    user.collaboration_preference = collaboration_mode

    bootstrap_team(db, programme, user)

    if start_first_project:
        create_project(db, programme, user)

    db.flush()
    return programme
