"""Profile, onboarding and dashboard endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import NotFound, ValidationFailed
from app.database.connection import get_db
from app.models import CareerTrack, Programme, User, VerificationRecord
from app.schemas.user import OnboardingIn, UserOut, UserUpdate
from app.services import workplace_service
from app.services.programme_service import create_programme

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(payload: UserUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(user, field, value)
    db.flush()
    return user


@router.post("/me/onboarding")
def onboarding(
    payload: OnboardingIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    track = db.scalar(select(CareerTrack).where(CareerTrack.slug == payload.career_track_slug))
    if not track:
        raise ValidationFailed("Choose one of the available career paths.")

    user.career_track_id = track.id
    user.experience_level = payload.experience_level
    user.skills = payload.skills
    user.professional_interests = payload.professional_interests
    user.learning_objectives = payload.learning_objectives
    user.headline = payload.headline or f"{payload.experience_level.title()} {track.name} candidate"
    user.preferred_duration_months = payload.duration_months
    user.collaboration_preference = payload.collaboration_preference
    user.onboarding_completed = True

    programme = db.scalar(
        select(Programme)
        .where(Programme.user_id == user.id, Programme.status == "active")
        .order_by(Programme.created_at.desc())
        .limit(1)
    )
    if not programme:
        programme = create_programme(
            db,
            user,
            career_track=track,
            duration_months=payload.duration_months,
            collaboration_mode=payload.collaboration_preference,
            start_first_project=payload.start_project,
        )
    db.flush()
    return {"user": UserOut.model_validate(user), "programme_id": programme.id}


@router.get("/me/dashboard")
def dashboard(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    return workplace_service.dashboard(db, user, programme)


@router.get("/me/experience-record")
def experience_record(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    records = db.scalars(
        select(VerificationRecord)
        .where(VerificationRecord.user_id == user.id)
        .order_by(VerificationRecord.verified_at.desc())
    ).all()
    return {
        "holder": user.full_name,
        "programme": programme.title,
        "organisation": programme.organisation.name if programme.organisation else "Intern-Net Labs",
        "disclaimer": (
            "This record documents verified work completed in the Intern-Net simulated workplace. "
            "It is not an employer reference and does not constitute employment experience."
        ),
        "verifications": [
            {
                "category": record.category,
                "reference": record.reference,
                "evidence": record.evidence,
                "verified_at": record.verified_at,
            }
            for record in records
        ],
    }
