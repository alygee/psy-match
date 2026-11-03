"""Переходы заявки на стороне психолога и истечение сроков.

Каждый переход — условный UPDATE по текущему статусу, поэтому повторные
и конкурирующие действия не меняют заявку дважды.
"""

import logging
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from app.models.booking_request import BookingRequest, BookingStatus
from app.models.slot import Slot, SlotStatus
from app.models.status_history import StatusActor, StatusHistory
from app.schemas.booking import BookingSlot, PsychologistBookingResponse
from app.services import clock
from app.services.profiles import as_utc

logger = logging.getLogger(__name__)


def _opt_utc(value: datetime | None) -> datetime | None:
    return as_utc(value) if value else None


def to_response(request: BookingRequest, slot: Slot) -> PsychologistBookingResponse:
    return PsychologistBookingResponse(
        id=request.id,
        status=request.status.value,
        client_name=request.client_name,
        format=request.format,
        slot=BookingSlot(
            id=slot.id,
            starts_at=as_utc(slot.starts_at),
            ends_at=as_utc(slot.ends_at),
            format=slot.format.value,
        ),
        alternative_proposed=request.alternative_proposed,
        meeting_url=request.meeting_url,
        psychologist_deadline_at=_opt_utc(request.psychologist_deadline_at),
        client_deadline_at=_opt_utc(request.client_deadline_at),
        created_at=as_utc(request.created_at),
    )


def list_for_psychologist(db: Session, psychologist_id: int) -> list[PsychologistBookingResponse]:
    rows = db.execute(
        select(BookingRequest, Slot)
        .join(Slot, Slot.id == BookingRequest.slot_id)
        .where(BookingRequest.psychologist_id == psychologist_id)
        .order_by(BookingRequest.created_at.desc(), BookingRequest.id.desc())
    ).all()
    return [to_response(request, slot) for request, slot in rows]


def _load(db: Session, request_id: int, psychologist_id: int) -> PsychologistBookingResponse:
    db.expire_all()
    row = db.execute(
        select(BookingRequest, Slot)
        .join(Slot, Slot.id == BookingRequest.slot_id)
        .where(BookingRequest.id == request_id, BookingRequest.psychologist_id == psychologist_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Request not found")
    return to_response(*row)


def _history(db: Session, request_id: int, old: BookingStatus, new: BookingStatus, actor: StatusActor) -> None:
    db.add(
        StatusHistory(
            request_id=request_id,
            from_status=old,
            to_status=new,
            actor=actor,
            changed_at=clock.now_utc(),
        )
    )


def _release_slot(db: Session, slot_id: int) -> None:
    db.execute(
        update(Slot)
        .where(Slot.id == slot_id, Slot.status == SlotStatus.HELD)
        .values(status=SlotStatus.AVAILABLE, version=Slot.version + 1)
        .execution_options(synchronize_session=False)
    )


def _respond(
    db: Session,
    request_id: int,
    psychologist_id: int,
    new_status: BookingStatus,
    **values: object,
) -> BookingRequest:
    """Атомарно переводит заявку из «ждёт психолога», пока не истёк срок ответа."""
    now = clock.now_utc()
    request = db.scalar(
        select(BookingRequest).where(
            BookingRequest.id == request_id, BookingRequest.psychologist_id == psychologist_id
        )
    )
    if request is None:
        raise HTTPException(status_code=404, detail="Request not found")
    result = db.execute(
        update(BookingRequest)
        .where(
            BookingRequest.id == request_id,
            BookingRequest.psychologist_id == psychologist_id,
            BookingRequest.status == BookingStatus.AWAITING_PSYCHOLOGIST,
            BookingRequest.psychologist_deadline_at > now,
        )
        .values(status=new_status, **values)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Request was already processed or its deadline passed")
    _history(db, request_id, BookingStatus.AWAITING_PSYCHOLOGIST, new_status, StatusActor.PSYCHOLOGIST)
    return request


def confirm(db: Session, request_id: int, psychologist_id: int) -> PsychologistBookingResponse:
    deadline = clock.add_business_hours(clock.now_utc(), clock.RESPONSE_SLA)
    _respond(db, request_id, psychologist_id, BookingStatus.AWAITING_CLIENT, client_deadline_at=deadline)
    db.commit()
    logger.info("booking confirmed by psychologist request_id=%s", request_id)
    return _load(db, request_id, psychologist_id)


def propose_time(
    db: Session, request_id: int, psychologist_id: int, alternative_slot_id: int
) -> PsychologistBookingResponse:
    now = clock.now_utc()
    alternative = db.get(Slot, alternative_slot_id)
    if alternative is None or alternative.psychologist_id != psychologist_id:
        raise HTTPException(status_code=404, detail="Slot not found")
    request = _respond(
        db,
        request_id,
        psychologist_id,
        BookingStatus.AWAITING_CLIENT,
        slot_id=alternative_slot_id,
        alternative_proposed=True,
        client_deadline_at=clock.add_business_hours(now, clock.RESPONSE_SLA),
    )
    original_slot_id = request.slot_id
    held = db.execute(
        update(Slot)
        .where(
            Slot.id == alternative_slot_id,
            Slot.psychologist_id == psychologist_id,
            Slot.status == SlotStatus.AVAILABLE,
            Slot.starts_at > now,
        )
        .values(status=SlotStatus.HELD, version=Slot.version + 1)
        .execution_options(synchronize_session=False)
    )
    if held.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Alternative time is no longer available")
    _release_slot(db, original_slot_id)
    db.commit()
    logger.info("alternative proposed request_id=%s slot_id=%s", request_id, alternative_slot_id)
    return _load(db, request_id, psychologist_id)


def decline(db: Session, request_id: int, psychologist_id: int) -> PsychologistBookingResponse:
    request = _respond(db, request_id, psychologist_id, BookingStatus.DECLINED)
    _release_slot(db, request.slot_id)
    db.commit()
    logger.info("booking declined request_id=%s", request_id)
    return _load(db, request_id, psychologist_id)


ACTIVE_STATUSES = (
    BookingStatus.AWAITING_PSYCHOLOGIST,
    BookingStatus.AWAITING_CLIENT,
    BookingStatus.CONFIRMED,
)


def set_meeting_link(
    db: Session, request_id: int, psychologist_id: int, meeting_url: str
) -> PsychologistBookingResponse:
    request = db.scalar(
        select(BookingRequest).where(
            BookingRequest.id == request_id, BookingRequest.psychologist_id == psychologist_id
        )
    )
    if request is None:
        raise HTTPException(status_code=404, detail="Request not found")
    if request.format != "online":
        raise HTTPException(status_code=422, detail="Meeting link is only for online consultations")
    if request.status not in ACTIVE_STATUSES:
        raise HTTPException(status_code=409, detail="Request is closed")
    request.meeting_url = meeting_url
    db.commit()
    return _load(db, request_id, psychologist_id)


def expire_overdue(db: Session) -> int:
    """Закрывает заявки с истёкшим сроком ответа и освобождает их слоты ровно один раз."""
    now = clock.now_utc()
    candidates = db.execute(
        select(BookingRequest.id, BookingRequest.status, BookingRequest.slot_id).where(
            or_(
                and_(
                    BookingRequest.status == BookingStatus.AWAITING_PSYCHOLOGIST,
                    BookingRequest.psychologist_deadline_at <= now,
                ),
                and_(
                    BookingRequest.status == BookingStatus.AWAITING_CLIENT,
                    BookingRequest.client_deadline_at <= now,
                ),
            )
        )
    ).all()
    expired = 0
    for request_id, old_status, slot_id in candidates:
        result = db.execute(
            update(BookingRequest)
            .where(BookingRequest.id == request_id, BookingRequest.status == old_status)
            .values(status=BookingStatus.EXPIRED)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            db.rollback()
            continue
        _release_slot(db, slot_id)
        _history(db, request_id, old_status, BookingStatus.EXPIRED, StatusActor.SYSTEM)
        db.commit()
        expired += 1
        logger.info("booking expired request_id=%s", request_id)
    return expired
