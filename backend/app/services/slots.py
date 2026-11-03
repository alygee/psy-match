from datetime import UTC

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.slot import Slot, SlotFormat, SlotStatus
from app.models.user import User, UserRole
from app.schemas.slot import SlotCreateRequest, SlotUpdateRequest


def create_slot(
    db: Session,
    psychologist_id: int,
    data: SlotCreateRequest,
) -> Slot:
    psychologist = db.get(User, psychologist_id)
    if psychologist is None or psychologist.role != UserRole.PSYCHOLOGIST or not psychologist.is_active:
        raise HTTPException(status_code=404, detail="Psychologist not found")

    starts_at = data.starts_at.astimezone(UTC)
    ends_at = data.ends_at.astimezone(UTC)
    conflicting_slot = db.scalar(
        select(Slot.id).where(
            Slot.psychologist_id == psychologist_id,
            Slot.status.in_([SlotStatus.AVAILABLE, SlotStatus.HELD, SlotStatus.CONFIRMED]),
            Slot.starts_at < ends_at,
            Slot.ends_at > starts_at,
        )
    )
    if conflicting_slot is not None:
        raise HTTPException(status_code=409, detail="Time overlaps another slot")

    slot = Slot(
        psychologist_id=psychologist_id,
        starts_at=starts_at,
        ends_at=ends_at,
        format=SlotFormat(data.format),
        status=SlotStatus.AVAILABLE,
        version=1,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


def update_available_slot(
    db: Session,
    slot_id: int,
    data: SlotUpdateRequest,
    *,
    psychologist_id: int | None = None,
) -> Slot:
    existing = db.get(Slot, slot_id)
    if existing is None or (
        psychologist_id is not None and existing.psychologist_id != psychologist_id
    ):
        raise HTTPException(status_code=404, detail="Slot not found")

    starts_at = data.starts_at.astimezone(UTC)
    ends_at = data.ends_at.astimezone(UTC)
    overlapping_slot = db.scalar(
        select(Slot.id).where(
            Slot.psychologist_id == existing.psychologist_id,
            Slot.id != slot_id,
            Slot.status.in_([SlotStatus.AVAILABLE, SlotStatus.HELD, SlotStatus.CONFIRMED]),
            Slot.starts_at < ends_at,
            Slot.ends_at > starts_at,
        )
    )
    if overlapping_slot is not None:
        raise HTTPException(status_code=409, detail="Time overlaps another slot")

    conditions = [Slot.id == slot_id, Slot.status == SlotStatus.AVAILABLE, Slot.version == data.version]
    if psychologist_id is not None:
        conditions.append(Slot.psychologist_id == psychologist_id)
    result = db.execute(
        update(Slot)
        .where(*conditions)
        .values(
            starts_at=starts_at,
            ends_at=ends_at,
            format=SlotFormat(data.format),
            version=Slot.version + 1,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        existing = db.get(Slot, slot_id)
        if existing is None or (
            psychologist_id is not None and existing.psychologist_id != psychologist_id
        ):
            raise HTTPException(status_code=404, detail="Slot not found")
        raise HTTPException(status_code=409, detail="Slot changed or is no longer available")

    db.commit()
    slot = db.get(Slot, slot_id)
    if slot is None:
        raise HTTPException(status_code=404, detail="Slot not found")
    return slot
