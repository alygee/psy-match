import logging
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.booking_request import BookingRequest, BookingStatus, ContactType
from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.request_token import RequestToken
from app.models.slot import Slot, SlotStatus
from app.models.status_history import StatusActor
from app.schemas.booking import BookingCreateRequest, BookingSlot, BookingStatusResponse
from app.security.tokens import create_session_token, hash_session_token
from app.services import clock, transitions
from app.services.profiles import as_utc, available_slots, public_slot
from app.services.transitions import Event

# В лог пишутся только идентификаторы, никогда имя или контакт клиента.
logger = logging.getLogger(__name__)

SLOT_TAKEN_MESSAGE = "Это время уже занято. Выберите другое свободное время."


def _published_profile(db: Session, psychologist_id: int) -> PsychologistProfile | None:
    return db.scalar(
        select(PsychologistProfile).where(
            PsychologistProfile.user_id == psychologist_id,
            PsychologistProfile.status == ProfileStatus.PUBLISHED,
        )
    )


def _conflict(db: Session, psychologist_id: int) -> HTTPException:
    slots = available_slots(db, [psychologist_id])
    return HTTPException(
        status_code=409,
        detail={
            "message": SLOT_TAKEN_MESSAGE,
            "available_slots": [public_slot(s).model_dump(mode="json") for s in slots],
        },
    )


def create_booking_request(db: Session, data: BookingCreateRequest) -> tuple[BookingRequest, str]:
    slot = db.get(Slot, data.slot_id)
    if slot is None or _published_profile(db, slot.psychologist_id) is None:
        raise HTTPException(status_code=404, detail="Slot not found")
    if slot.format.value != data.format:
        raise HTTPException(status_code=422, detail="Format does not match the selected time")
    psychologist_id = slot.psychologist_id
    now = clock.now_utc()

    # Атомарный захват: условный UPDATE проходит только у одной конкурирующей транзакции.
    result = db.execute(
        update(Slot)
        .where(
            Slot.id == data.slot_id,
            Slot.status == SlotStatus.AVAILABLE,
            Slot.starts_at > now,
        )
        .values(status=SlotStatus.HELD, version=Slot.version + 1)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        logger.info("booking conflict slot_id=%s", data.slot_id)
        raise _conflict(db, psychologist_id)

    request = BookingRequest(
        psychologist_id=psychologist_id,
        slot_id=data.slot_id,
        format=data.format,
        client_name=data.client_name,
        contact_type=ContactType(data.contact_type),
        contact_value=data.contact_value,
        status=BookingStatus.AWAITING_PSYCHOLOGIST,
        psychologist_deadline_at=clock.add_business_hours(now, clock.RESPONSE_SLA),
        created_at=now,
        consent_at=now,
    )
    db.add(request)
    db.flush()
    token = create_session_token()
    db.add(RequestToken(request_id=request.id, token_hash=hash_session_token(token), created_at=now))
    transitions.record(
        db, request.id, None, BookingStatus.AWAITING_PSYCHOLOGIST, StatusActor.CLIENT, Event.REQUEST_CREATED
    )
    db.commit()
    logger.info("booking created request_id=%s slot_id=%s", request.id, data.slot_id)
    return request, token


NOT_FOUND = HTTPException(status_code=404, detail="Request not found")


def _booking_slot(slot: Slot | None) -> BookingSlot | None:
    if slot is None:
        return None
    return BookingSlot(
        id=slot.id,
        starts_at=as_utc(slot.starts_at),
        ends_at=as_utc(slot.ends_at),
        format=slot.format.value,
    )


def _opt_utc(value: datetime | None) -> datetime | None:
    return as_utc(value) if value else None


def _find_by_token(db: Session, token: str) -> tuple[BookingRequest, Slot, PsychologistProfile] | None:
    row = db.execute(
        select(BookingRequest, Slot, PsychologistProfile)
        .join(RequestToken, RequestToken.request_id == BookingRequest.id)
        .join(Slot, Slot.id == BookingRequest.slot_id)
        .join(PsychologistProfile, PsychologistProfile.user_id == BookingRequest.psychologist_id)
        .where(RequestToken.token_hash == hash_session_token(token))
    ).first()
    return None if row is None else (row[0], row[1], row[2])


def _request_by_token(db: Session, token: str) -> BookingRequest:
    row = _find_by_token(db, token)
    if row is None:
        raise NOT_FOUND
    return row[0]


def get_request_status(db: Session, token: str) -> BookingStatusResponse | None:
    row = _find_by_token(db, token)
    if row is None:
        return None
    request, slot, profile = row
    # Адрес и ссылка — только для подтверждённой записи (в том числе во время переноса).
    booked = request.status in (BookingStatus.CONFIRMED, BookingStatus.RESCHEDULE_REQUESTED)
    pending = db.get(Slot, request.pending_slot_id) if request.pending_slot_id else None
    return BookingStatusResponse(
        status=request.status.value,
        psychologist_name=profile.display_name,
        psychologist_slug=profile.slug,
        format=request.format,
        starts_at=as_utc(slot.starts_at),
        ends_at=as_utc(slot.ends_at),
        psychologist_deadline_at=_opt_utc(request.psychologist_deadline_at),
        client_deadline_at=_opt_utc(request.client_deadline_at),
        alternative_proposed=request.alternative_proposed,
        exact_address=profile.exact_address if booked and request.format == "offline" else None,
        meeting_url=request.meeting_url if booked and request.format == "online" else None,
        pending_slot=_booking_slot(pending),
        reschedule_initiator=request.reschedule_initiator.value if request.reschedule_initiator else None,
        reschedule_deadline_at=_opt_utc(request.reschedule_deadline_at),
    )


def _finish(db: Session, token: str, ok: bool, message: str) -> BookingStatusResponse:
    if not ok:
        db.rollback()
        raise HTTPException(status_code=409, detail=message)
    db.commit()
    db.expire_all()
    status = get_request_status(db, token)
    assert status is not None
    return status


def client_confirm(db: Session, token: str) -> BookingStatusResponse:
    """Клиент подтверждает время психолога или предложенный психологом перенос."""
    request = _request_by_token(db, token)
    now = clock.now_utc()
    if request.status == BookingStatus.RESCHEDULE_REQUESTED:
        ok = request.reschedule_initiator == StatusActor.PSYCHOLOGIST and transitions.apply_reschedule(
            db, request, StatusActor.CLIENT
        )
        return _finish(db, token, ok, "Request cannot be confirmed now")
    request_id, slot_id = request.id, request.slot_id
    ok = transitions.move_request(
        db,
        request_id,
        BookingStatus.AWAITING_CLIENT,
        BookingStatus.CONFIRMED,
        BookingRequest.client_deadline_at > now,
    ) and transitions.move_slot(db, slot_id, (SlotStatus.HELD,), SlotStatus.CONFIRMED)
    if ok:
        transitions.record(
            db, request_id, BookingStatus.AWAITING_CLIENT, BookingStatus.CONFIRMED, StatusActor.CLIENT,
            Event.CLIENT_CONFIRMED,
        )
        logger.info("booking confirmed by client request_id=%s", request_id)
    return _finish(db, token, ok, "Request cannot be confirmed now")


def client_cancel(db: Session, token: str) -> BookingStatusResponse:
    request = _request_by_token(db, token)
    ok = transitions.cancel(db, request, StatusActor.CLIENT)
    if ok:
        logger.info("booking cancelled by client request_id=%s", request.id)
    return _finish(db, token, ok, "Request cannot be cancelled")


def client_decline_reschedule(db: Session, token: str) -> BookingStatusResponse:
    request = _request_by_token(db, token)
    ok = request.reschedule_initiator == StatusActor.PSYCHOLOGIST and transitions.drop_reschedule(
        db, request, StatusActor.CLIENT, Event.RESCHEDULE_DECLINED
    )
    return _finish(db, token, ok, "No reschedule to decline")


def client_reschedule(db: Session, token: str, slot_id: int) -> BookingStatusResponse:
    """Клиент выбирает новое свободное время; прежняя запись остаётся до ответа психолога."""
    request = _request_by_token(db, token)
    slot = db.get(Slot, slot_id)
    if slot is None or slot.psychologist_id != request.psychologist_id:
        raise HTTPException(status_code=404, detail="Slot not found")
    if slot.format.value != request.format:
        raise HTTPException(status_code=422, detail="Format does not match the booking")
    now = clock.now_utc()
    ok = transitions.move_request(
        db,
        request.id,
        BookingStatus.CONFIRMED,
        BookingStatus.RESCHEDULE_REQUESTED,
        pending_slot_id=slot_id,
        reschedule_initiator=StatusActor.CLIENT,
        reschedule_deadline_at=clock.add_business_hours(now, clock.RESPONSE_SLA),
    ) and transitions.hold_slot(db, slot_id, request.psychologist_id, now)
    if ok:
        transitions.record(
            db, request.id, BookingStatus.CONFIRMED, BookingStatus.RESCHEDULE_REQUESTED, StatusActor.CLIENT,
            Event.RESCHEDULE_REQUESTED,
        )
    return _finish(db, token, ok, "Time is no longer available or the booking cannot be moved")
