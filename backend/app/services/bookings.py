import logging

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.booking_request import BookingRequest, BookingStatus, ContactType
from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.request_token import RequestToken
from app.models.slot import Slot, SlotStatus
from app.models.status_history import StatusActor, StatusHistory
from app.schemas.booking import BookingCreateRequest, BookingStatusResponse
from app.security.tokens import create_session_token, hash_session_token
from app.services import clock
from app.services.profiles import as_utc, available_slots, public_slot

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
    )
    db.add(request)
    db.flush()
    token = create_session_token()
    db.add(RequestToken(request_id=request.id, token_hash=hash_session_token(token), created_at=now))
    db.add(
        StatusHistory(
            request_id=request.id,
            from_status=None,
            to_status=BookingStatus.AWAITING_PSYCHOLOGIST,
            actor=StatusActor.CLIENT,
            changed_at=now,
        )
    )
    db.commit()
    logger.info("booking created request_id=%s slot_id=%s", request.id, data.slot_id)
    return request, token


def _find_by_token(db: Session, token: str):
    return db.execute(
        select(BookingRequest, Slot, PsychologistProfile)
        .join(RequestToken, RequestToken.request_id == BookingRequest.id)
        .join(Slot, Slot.id == BookingRequest.slot_id)
        .join(PsychologistProfile, PsychologistProfile.user_id == BookingRequest.psychologist_id)
        .where(RequestToken.token_hash == hash_session_token(token))
    ).first()


def get_request_status(db: Session, token: str) -> BookingStatusResponse | None:
    row = _find_by_token(db, token)
    if row is None:
        return None
    request, slot, profile = row
    confirmed = request.status == BookingStatus.CONFIRMED
    return BookingStatusResponse(
        status=request.status.value,
        psychologist_name=profile.display_name,
        psychologist_slug=profile.slug,
        format=request.format,
        starts_at=as_utc(slot.starts_at),
        ends_at=as_utc(slot.ends_at),
        psychologist_deadline_at=as_utc(request.psychologist_deadline_at)
        if request.psychologist_deadline_at
        else None,
        client_deadline_at=as_utc(request.client_deadline_at) if request.client_deadline_at else None,
        alternative_proposed=request.alternative_proposed,
        exact_address=profile.exact_address if confirmed and request.format == "offline" else None,
        meeting_url=request.meeting_url if confirmed and request.format == "online" else None,
    )


def client_confirm(db: Session, token: str) -> BookingStatusResponse:
    """Клиент подтверждает время: заявка → confirmed, слот held → confirmed, атомарно."""
    row = _find_by_token(db, token)
    if row is None:
        raise HTTPException(status_code=404, detail="Request not found")
    request = row[0]
    request_id, slot_id = request.id, request.slot_id
    now = clock.now_utc()
    result = db.execute(
        update(BookingRequest)
        .where(
            BookingRequest.id == request_id,
            BookingRequest.status == BookingStatus.AWAITING_CLIENT,
            BookingRequest.client_deadline_at > now,
        )
        .values(status=BookingStatus.CONFIRMED)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Request cannot be confirmed now")
    slot_update = db.execute(
        update(Slot)
        .where(Slot.id == slot_id, Slot.status == SlotStatus.HELD)
        .values(status=SlotStatus.CONFIRMED, version=Slot.version + 1)
        .execution_options(synchronize_session=False)
    )
    if slot_update.rowcount != 1:
        db.rollback()
        logger.error("held slot missing on client confirm request_id=%s", request_id)
        raise HTTPException(status_code=409, detail="Request cannot be confirmed now")
    db.add(
        StatusHistory(
            request_id=request_id,
            from_status=BookingStatus.AWAITING_CLIENT,
            to_status=BookingStatus.CONFIRMED,
            actor=StatusActor.CLIENT,
            changed_at=now,
        )
    )
    db.commit()
    db.expire_all()
    logger.info("booking confirmed by client request_id=%s", request_id)
    status = get_request_status(db, token)
    assert status is not None
    return status
