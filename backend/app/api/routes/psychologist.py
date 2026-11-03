from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models.booking_request import StatusActor
from app.models.slot import Slot
from app.models.user import User, UserRole
from app.schemas.booking import (
    MeetingLinkRequest,
    ProposeTimeRequest,
    PsychologistBookingResponse,
)
from app.schemas.slot import SlotCreateRequest, SlotResponse, SlotUpdateRequest
from app.security.sessions import require_role
from app.services import booking_actions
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


@router.get("/booking-requests", response_model=list[PsychologistBookingResponse])
def list_booking_requests(
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> list[PsychologistBookingResponse]:
    return booking_actions.list_for_psychologist(db, psychologist.id)


@router.post("/booking-requests/{request_id}/confirm", response_model=PsychologistBookingResponse)
def confirm_booking_request(
    request_id: int,
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> PsychologistBookingResponse:
    return booking_actions.confirm(db, request_id, psychologist.id)


@router.post("/booking-requests/{request_id}/propose-time", response_model=PsychologistBookingResponse)
def propose_booking_time(
    request_id: int,
    data: ProposeTimeRequest,
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> PsychologistBookingResponse:
    return booking_actions.propose_time(db, request_id, psychologist.id, data.alternative_slot_id)


@router.post("/booking-requests/{request_id}/decline", response_model=PsychologistBookingResponse)
def decline_booking_request(
    request_id: int,
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> PsychologistBookingResponse:
    return booking_actions.decline(db, request_id, psychologist.id)


@router.patch("/booking-requests/{request_id}/meeting-link", response_model=PsychologistBookingResponse)
def set_meeting_link(
    request_id: int,
    data: MeetingLinkRequest,
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> PsychologistBookingResponse:
    return booking_actions.set_meeting_link(db, request_id, psychologist.id, data.meeting_url)


@router.post("/booking-requests/{request_id}/cancel", response_model=PsychologistBookingResponse)
def cancel_booking_request(
    request_id: int,
    db: Session = Depends(get_db_session),
    psychologist: User = Depends(psychologist_required),
) -> PsychologistBookingResponse:
    return booking_actions.cancel(db, request_id, StatusActor.PSYCHOLOGIST, psychologist.id)
