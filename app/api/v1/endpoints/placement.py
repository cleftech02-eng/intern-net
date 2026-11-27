"""Company placement hub."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.exceptions import Conflict, NotFound
from app.database.connection import get_db
from app.models import Application, Company, Opportunity, PortfolioEntry, User
from app.schemas.growth import ApplicationIn, ApplicationOut, CompanyOut, OpportunityOut

router = APIRouter(tags=["placement"])


@router.get("/companies", response_model=list[CompanyOut])
def companies(db: Session = Depends(get_db)) -> list[Company]:
    return list(db.scalars(select(Company).where(Company.is_verified.is_(True))).all())


@router.get("/opportunities", response_model=list[OpportunityOut])
def opportunities(
    career_track: str | None = None, db: Session = Depends(get_db)
) -> list[Opportunity]:
    query = select(Opportunity).where(Opportunity.status == "open")
    if career_track:
        query = query.where(Opportunity.career_track_slug == career_track)
    return list(db.scalars(query).all())


@router.get("/opportunities/{opportunity_id}")
def opportunity_detail(opportunity_id: str, db: Session = Depends(get_db)) -> dict:
    opportunity = db.get(Opportunity, opportunity_id)
    if not opportunity:
        raise NotFound("Opportunity")
    company = db.get(Company, opportunity.company_id)
    applications = db.scalars(
        select(Application).where(Application.opportunity_id == opportunity.id)
    ).all()
    return {
        "opportunity": OpportunityOut.model_validate(opportunity),
        "company": CompanyOut.model_validate(company) if company else None,
        "applicant_count": len(applications),
    }


@router.get("/applications", response_model=list[ApplicationOut])
def my_applications(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Application]:
    return list(
        db.scalars(
            select(Application)
            .where(Application.user_id == user.id)
            .order_by(Application.created_at.desc())
        ).all()
    )


@router.post("/applications", status_code=201, response_model=ApplicationOut)
def apply(
    payload: ApplicationIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Application:
    opportunity = db.get(Opportunity, payload.opportunity_id)
    if not opportunity or opportunity.status != "open":
        raise NotFound("Open opportunity")
    existing = db.scalar(
        select(Application).where(
            Application.opportunity_id == opportunity.id, Application.user_id == user.id
        )
    )
    if existing:
        raise Conflict("You have already applied to this opportunity.")
    if payload.portfolio_entry_id:
        entry = db.get(PortfolioEntry, payload.portfolio_entry_id)
        if not entry or entry.user_id != user.id:
            raise NotFound("Portfolio entry")
        if not entry.verified:
            raise Conflict("Only verified portfolio entries can be shared with companies.")
    application = Application(
        opportunity_id=opportunity.id,
        user_id=user.id,
        portfolio_entry_id=payload.portfolio_entry_id,
        cover_note=payload.cover_note,
        consent_share_profile=payload.consent_share_profile,
        status="submitted",
    )
    db.add(application)
    db.flush()
    return application


@router.post("/applications/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw(
    application_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Application:
    application = db.get(Application, application_id)
    if not application or application.user_id != user.id:
        raise NotFound("Application")
    application.status = "withdrawn"
    db.flush()
    return application
