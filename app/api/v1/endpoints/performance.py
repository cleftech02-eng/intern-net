"""Performance records, weights and appeals."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.core.exceptions import Conflict, NotFound
from app.database.connection import get_db
from app.models import Appeal, PerformanceRecord, Programme, User
from app.schemas.growth import AppealIn, PerformanceOut
from app.simulation.manager.performance_monitor import DEFAULT_WEIGHTS
from app.services.performance_service import weights_for

router = APIRouter(prefix="/performance", tags=["performance"])


@router.get("", response_model=list[PerformanceOut])
def records(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[PerformanceRecord]:
    return list(
        db.scalars(
            select(PerformanceRecord)
            .where(PerformanceRecord.user_id == user.id)
            .order_by(PerformanceRecord.created_at.desc())
        ).all()
    )


@router.get("/reports")
def reports(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    items = list(
        db.scalars(
            select(PerformanceRecord)
            .where(PerformanceRecord.user_id == user.id)
            .order_by(PerformanceRecord.created_at.desc())
        ).all()
    )
    latest = items[0] if items else None
    return {
        "weights": weights_for(programme) or DEFAULT_WEIGHTS,
        "latest": latest,
        "history": [
            {
                "id": r.id,
                "overall_score": r.overall_score,
                "project_id": r.project_id,
                "status": r.status,
                "created_at": r.created_at,
            }
            for r in items
        ],
        "disclaimer": (
            "Scores are derived from recorded task completion, submission reviews and collaboration "
            "activity. No score is generated without supporting evidence."
        ),
    }


@router.post("/{record_id}/appeal", status_code=201)
def appeal(
    record_id: str,
    payload: AppealIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    record = db.get(PerformanceRecord, record_id)
    if not record or record.user_id != user.id:
        raise NotFound("Performance record")
    existing = db.scalar(
        select(Appeal).where(
            Appeal.performance_record_id == record.id, Appeal.status.in_(["open", "under_review"])
        )
    )
    if existing:
        raise Conflict("An appeal for this record is already open.")
    item = Appeal(
        performance_record_id=record.id,
        user_id=user.id,
        reason=payload.reason,
        status="open",
    )
    db.add(item)
    db.flush()
    return {"id": item.id, "status": item.status, "message": "Appeal received for manager review."}


@router.get("/appeals")
def my_appeals(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict]:
    items = db.scalars(
        select(Appeal).where(Appeal.user_id == user.id).order_by(Appeal.created_at.desc())
    ).all()
    return [
        {"id": a.id, "record_id": a.performance_record_id, "status": a.status, "reason": a.reason, "created_at": a.created_at}
        for a in items
    ]
