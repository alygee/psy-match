from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models.psychologist_profile import ProfileStatus, PsychologistProfile

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/psychologists/{slug}")
def get_public_psychologist(
    slug: str,
    db: Session = Depends(get_db_session),
) -> dict[str, object]:
    profile = db.scalar(
        select(PsychologistProfile).where(
            PsychologistProfile.slug == slug,
            PsychologistProfile.status == ProfileStatus.PUBLISHED,
        )
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return {
        "slug": profile.slug,
        "display_name": profile.display_name,
        "bio": profile.bio,
        "price_rub": profile.price_rub,
        "formats": profile.formats,
        "neighborhood": profile.neighborhood,
    }
