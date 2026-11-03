from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models.slot import Slot
from app.models.user import User, UserRole
from app.schemas.slot import SlotCreateRequest, SlotResponse, SlotUpdateRequest
from app.security.sessions import require_role
from app.services.slots import create_slot, update_available_slot

router = APIRouter(prefix="/psychologist", tags=["psychologist"])
psychologist_required = require_role(UserRole.PSYCHOLOGIST)


@router.get("/slots", response_model=list[SlotResponse])
def list_slots(
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> list[Slot]:
    return list(
        db.scalars(
            select(Slot)
            .where(Slot.psychologist_id == psychologist.id)
            .order_by(Slot.starts_at)
        ).all()
    )


@router.post("/slots", response_model=SlotResponse, status_code=status.HTTP_201_CREATED)
def add_slot(
    data: SlotCreateRequest,
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> Slot:
    return create_slot(db, psychologist.id, data)


@router.patch("/slots/{slot_id}", response_model=SlotResponse)
def edit_slot(
    slot_id: int,
    data: SlotUpdateRequest,
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> Slot:
    return update_available_slot(db, slot_id, data, psychologist_id=psychologist.id)
