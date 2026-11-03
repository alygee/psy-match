from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.slot import Slot, SlotFormat, SlotStatus
from app.schemas.public import (
    PublicPsychologistProfile,
    PublicPsychologistSummary,
    PublicSlot,
)


def _available_slots(
    db: Session,
    psychologist_ids: list[int],
    *,
    slot_format: SlotFormat | None = None,
    starts_from: datetime | None = None,
    starts_to: datetime | None = None,
) -> list[Slot]:
    if not psychologist_ids:
        return []
    now = datetime.now(UTC)
    lower = max(now, starts_from.astimezone(UTC)) if starts_from else now
    query = select(Slot).where(
        Slot.psychologist_id.in_(psychologist_ids),
        Slot.status == SlotStatus.AVAILABLE,
        Slot.starts_at >= lower,
    )
    if starts_to is not None:
        query = query.where(Slot.starts_at < starts_to.astimezone(UTC))
    if slot_format is not None:
        query = query.where(Slot.format == slot_format)
    return list(db.scalars(query.order_by(Slot.starts_at, Slot.id)))


def _as_utc(value: datetime) -> datetime:
    # SQLite теряет tzinfo; значения всегда хранятся в UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _summary(profile: PsychologistProfile, next_slot: Slot | None) -> dict[str, object]:
    return {
        "slug": profile.slug,
        "display_name": profile.display_name,
        "bio": profile.bio,
        "price_rub": profile.price_rub,
        "formats": profile.formats,
        "neighborhood": profile.neighborhood,
        "next_available_at": _as_utc(next_slot.starts_at) if next_slot else None,
    }


def list_public_psychologists(
    db: Session,
    *,
    slot_format: SlotFormat | None = None,
    starts_from: datetime | None = None,
    starts_to: datetime | None = None,
) -> list[PublicPsychologistSummary]:
    profiles = list(
        db.scalars(
            select(PsychologistProfile)
            .where(PsychologistProfile.status == ProfileStatus.PUBLISHED)
            .order_by(PsychologistProfile.display_name, PsychologistProfile.id)
        )
    )
    if slot_format is not None:
        profiles = [p for p in profiles if slot_format.value in p.formats]

    slots = _available_slots(
        db,
        [p.user_id for p in profiles],
        slot_format=slot_format,
        starts_from=starts_from,
        starts_to=starts_to,
    )
    next_slot: dict[int, Slot] = {}
    for slot in slots:
        next_slot.setdefault(slot.psychologist_id, slot)

    time_filtered = starts_from is not None or starts_to is not None
    return [
        PublicPsychologistSummary.model_validate(_summary(p, next_slot.get(p.user_id)))
        for p in profiles
        if not time_filtered or p.user_id in next_slot
    ]


def get_public_psychologist(db: Session, slug: str) -> PublicPsychologistProfile | None:
    profile = db.scalar(
        select(PsychologistProfile).where(
            PsychologistProfile.slug == slug,
            PsychologistProfile.status == ProfileStatus.PUBLISHED,
        )
    )
    if profile is None:
        return None
    slots = _available_slots(db, [profile.user_id])
    return PublicPsychologistProfile.model_validate(
        {
            **_summary(profile, slots[0] if slots else None),
            "slots": [
                PublicSlot(
                    id=s.id,
                    starts_at=_as_utc(s.starts_at),
                    ends_at=_as_utc(s.ends_at),
                    format=s.format.value,
                )
                for s in slots
            ],
        }
    )
