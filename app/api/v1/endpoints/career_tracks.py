"""Public career track catalogue."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound
from app.database.connection import get_db
from app.models import CareerTrack
from app.schemas.catalog import CareerTrackOut

router = APIRouter(prefix="/career-tracks", tags=["career tracks"])


@router.get("", response_model=list[CareerTrackOut])
def list_tracks(db: Session = Depends(get_db)) -> list[CareerTrack]:
    return list(db.scalars(select(CareerTrack).where(CareerTrack.is_active.is_(True))).all())


@router.get("/{slug}", response_model=CareerTrackOut)
def get_track(slug: str, db: Session = Depends(get_db)) -> CareerTrack:
    track = db.scalar(select(CareerTrack).where(CareerTrack.slug == slug))
    if not track:
        raise NotFound("Career track")
    return track
