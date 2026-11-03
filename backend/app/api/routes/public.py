from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models.slot import SlotFormat
from app.schemas.public import PublicPsychologistProfile, PublicPsychologistSummary
from app.services import profiles

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/psychologists", response_model=list[PublicPsychologistSummary])
def list_public_psychologists(
    slot_format: SlotFormat | None = Query(default=None, alias="format"),
    starts_from: datetime | None = Query(default=None, alias="from"),
    starts_to: datetime | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db_session),
) -> list[PublicPsychologistSummary]:
    for value in (starts_from, starts_to):
        if value is not None and value.tzinfo is None:
            raise HTTPException(status_code=422, detail="Time filters must include a timezone")
    return profiles.list_public_psychologists(
        db, slot_format=slot_format, starts_from=starts_from, starts_to=starts_to
    )


@router.get("/psychologists/{slug}", response_model=PublicPsychologistProfile)
def get_public_psychologist(
    slug: str,
    db: Session = Depends(get_db_session),
) -> PublicPsychologistProfile:
    profile = profiles.get_public_psychologist(db, slug)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile
