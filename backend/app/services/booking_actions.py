"""Действия психолога и администратора с заявками, истечение сроков.

Все переходы — условные UPDATE из app.services.transitions, поэтому
повторные и конкурирующие действия не меняют заявку дважды.
"""

import logging
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.orm import Session

from app.models.booking_request import BookingRequest, BookingStatus, StatusActor
from app.models.slot import Slot, SlotStatus
from app.schemas.booking import BookingSlot, PsychologistBookingResponse
from app.services import clock, transitions
from app.services.profiles import as_utc
from app.services.transitions import Event

logger = logging.getLogger(__name__)

NOT_FOUND = HTTPException(status_code=404, detail="Request not found")


def opt_utc(value: datetime | None) -> datetime | None:
    return as_utc(value) if value else None


def booking_slot(slot: Slot | None) -> BookingSlot | None:
    if slot is None:
        return None
    return BookingSlot(
        id=slot.id,
        starts_at=as_utc(slot.starts_at),
        ends_at=as_utc(slot.ends_at),
        format=slot.format.value,
    )


def to_response(db: Session, request: BookingRequest, slot: Slot) -> PsychologistBookingResponse:
    pending = db.get(Slot, request.pending_slot_id) if request.pending_slot_id else None
    return PsychologistBookingResponse(
        id=request.id,
        status=request.status.value,
        client_name=request.client_name,
        format=request.format,
        slot=booking_slot(slot),
        alternative_proposed=request.alternative_proposed,
        meeting_url=request.meeting_url,
        psychologist_deadline_at=opt_utc(request.psychologist_deadline_at),
        client_deadline_at=opt_utc(request.client_deadline_at),
        pending_slot=booking_slot(pending),
        reschedule_initiator=request.reschedule_initiator.value if request.reschedule_initiator else None,
        reschedule_deadline_at=opt_utc(request.reschedule_deadline_at),
        created_at=as_utc(request.created_at),
    )


def list_for_psychologist(db: Session, psychologist_id: int) -> list[PsychologistBookingResponse]:
    rows = db.execute(
        select(BookingRequest, Slot)
        .join(Slot, Slot.id == BookingRequest.slot_id)
        .where(BookingRequest.psychologist_id == psychologist_id)
        .order_by(BookingRequest.created_at.desc(), BookingRequest.id.desc())
    ).all()
    return [to_response(db, request, slot) for request, slot in rows]


def _get(db: Session, request_id: int, psychologist_id: int | None) -> BookingRequest:
    query = select(BookingRequest).where(BookingRequest.id == request_id)
    if psychologist_id is not None:
        query = query.where(BookingRequest.psychologist_id == psychologist_id)
    request = db.scalar(query)
    if request is None:
        raise NOT_FOUND
    return request


def _finish(
    db: Session, request_id: int, psychologist_id: int | None, ok: bool, message: str
) -> PsychologistBookingResponse:
    if not ok:
        db.rollback()
        raise HTTPException(status_code=409, detail=message)
    db.commit()
    db.expire_all()
    request = _get(db, request_id, psychologist_id)
    slot = db.get(Slot, request.slot_id)
    assert slot is not None
    return to_response(db, request, slot)


def _awaiting_response() -> tuple[ColumnElement[bool], ...]:
    # Ответ на новую заявку возможен только до истечения срока психолога.
    return (BookingRequest.psychologist_deadline_at > clock.now_utc(),)


def confirm(db: Session, request_id: int, psychologist_id: int) -> PsychologistBookingResponse:
    request = _get(db, request_id, psychologist_id)
    if request.status == BookingStatus.RESCHEDULE_REQUESTED:
        ok = request.reschedule_initiator == StatusActor.CLIENT and transitions.apply_reschedule(
            db, request, StatusActor.PSYCHOLOGIST
        )
        return _finish(db, request_id, psychologist_id, ok, "Reschedule cannot be accepted now")
    ok = transitions.move_request(
        db,
        request_id,
        BookingStatus.AWAITING_PSYCHOLOGIST,
        BookingStatus.AWAITING_CLIENT,
        *_awaiting_response(),
        client_deadline_at=clock.add_business_hours(clock.now_utc(), clock.RESPONSE_SLA),
    )
    if ok:
        transitions.record(
            db, request_id, BookingStatus.AWAITING_PSYCHOLOGIST, BookingStatus.AWAITING_CLIENT,
            StatusActor.PSYCHOLOGIST, Event.PSYCHOLOGIST_CONFIRMED,
        )
        logger.info("booking confirmed by psychologist request_id=%s", request_id)
    return _finish(db, request_id, psychologist_id, ok, "Request was already processed or its deadline passed")


def propose_time(
    db: Session, request_id: int, psychologist_id: int, alternative_slot_id: int
) -> PsychologistBookingResponse:
    """Новая заявка — другое время вместо исходного; подтверждённая запись — перенос."""
    request = _get(db, request_id, psychologist_id)
    alternative = db.get(Slot, alternative_slot_id)
    if alternative is None or alternative.psychologist_id != psychologist_id:
        raise HTTPException(status_code=404, detail="Slot not found")
    now = clock.now_utc()
    client_deadline = clock.add_business_hours(now, clock.RESPONSE_SLA)

    if request.status == BookingStatus.CONFIRMED:
        ok = transitions.move_request(
            db,
            request_id,
            BookingStatus.CONFIRMED,
            BookingStatus.RESCHEDULE_REQUESTED,
            pending_slot_id=alternative_slot_id,
            reschedule_initiator=StatusActor.PSYCHOLOGIST,
            reschedule_deadline_at=client_deadline,
        ) and transitions.hold_slot(db, alternative_slot_id, psychologist_id, now)
        if ok:
            transitions.record(
                db, request_id, BookingStatus.CONFIRMED, BookingStatus.RESCHEDULE_REQUESTED,
                StatusActor.PSYCHOLOGIST, Event.RESCHEDULE_REQUESTED,
            )
        return _finish(db, request_id, psychologist_id, ok, "Time is no longer available or booking cannot be moved")

    original_slot_id = request.slot_id
    ok = transitions.move_request(
        db,
        request_id,
        BookingStatus.AWAITING_PSYCHOLOGIST,
        BookingStatus.AWAITING_CLIENT,
        *_awaiting_response(),
        slot_id=alternative_slot_id,
        alternative_proposed=True,
        client_deadline_at=client_deadline,
    ) and transitions.hold_slot(db, alternative_slot_id, psychologist_id, now)
    if ok:
        transitions.move_slot(db, original_slot_id, (SlotStatus.HELD,), SlotStatus.AVAILABLE)
        transitions.record(
            db, request_id, BookingStatus.AWAITING_PSYCHOLOGIST, BookingStatus.AWAITING_CLIENT,
            StatusActor.PSYCHOLOGIST, Event.PSYCHOLOGIST_PROPOSED_TIME,
        )
        logger.info("alternative proposed request_id=%s slot_id=%s", request_id, alternative_slot_id)
    return _finish(db, request_id, psychologist_id, ok, "Request was already processed or time is unavailable")


def decline(db: Session, request_id: int, psychologist_id: int) -> PsychologistBookingResponse:
    request = _get(db, request_id, psychologist_id)
    if request.status == BookingStatus.RESCHEDULE_REQUESTED:
        ok = request.reschedule_initiator == StatusActor.CLIENT and transitions.drop_reschedule(
            db, request, StatusActor.PSYCHOLOGIST, Event.RESCHEDULE_DECLINED
        )
        return _finish(db, request_id, psychologist_id, ok, "No reschedule to decline")
    slot_id = request.slot_id
    ok = transitions.move_request(
        db,
        request_id,
        BookingStatus.AWAITING_PSYCHOLOGIST,
        BookingStatus.DECLINED,
        *_awaiting_response(),
    )
    if ok:
        transitions.move_slot(db, slot_id, (SlotStatus.HELD,), SlotStatus.AVAILABLE)
        transitions.record(
            db, request_id, BookingStatus.AWAITING_PSYCHOLOGIST, BookingStatus.DECLINED,
            StatusActor.PSYCHOLOGIST, Event.PSYCHOLOGIST_DECLINED,
        )
        logger.info("booking declined request_id=%s", request_id)
    return _finish(db, request_id, psychologist_id, ok, "Request was already processed or its deadline passed")


def cancel(
    db: Session, request_id: int, actor: StatusActor, psychologist_id: int | None = None
) -> PsychologistBookingResponse:
    """Отмена психологом (только своей заявки) или администратором (psychologist_id=None)."""
    request = _get(db, request_id, psychologist_id)
    ok = transitions.cancel(db, request, actor)
    if ok:
        logger.info("booking cancelled request_id=%s actor=%s", request_id, actor.value)
    return _finish(db, request_id, psychologist_id, ok, "Request cannot be cancelled")


def set_meeting_link(
    db: Session, request_id: int, psychologist_id: int, meeting_url: str
) -> PsychologistBookingResponse:
    request = _get(db, request_id, psychologist_id)
    if request.format != "online":
        raise HTTPException(status_code=422, detail="Meeting link is only for online consultations")
    if request.status not in transitions.ACTIVE_STATUSES:
        raise HTTPException(status_code=409, detail="Request is closed")
    request.meeting_url = meeting_url
    return _finish(db, request_id, psychologist_id, True, "")


def expire_overdue(db: Session) -> int:
    """Закрывает просроченные ответы ровно один раз.

    Новая заявка без ответа → expired, слот освобождается.
    Просроченный перенос → запись остаётся на прежнем времени, новое время освобождается.
    """
    now = clock.now_utc()
    candidates = db.scalars(
        select(BookingRequest).where(
            or_(
                and_(
                    BookingRequest.status == BookingStatus.AWAITING_PSYCHOLOGIST,
                    BookingRequest.psychologist_deadline_at <= now,
                ),
                and_(
                    BookingRequest.status == BookingStatus.AWAITING_CLIENT,
                    BookingRequest.client_deadline_at <= now,
                ),
                and_(
                    BookingRequest.status == BookingStatus.RESCHEDULE_REQUESTED,
                    BookingRequest.reschedule_deadline_at <= now,
                ),
            )
        )
    ).all()
    expired = 0
    for request in candidates:
        request_id, old, slot_id = request.id, request.status, request.slot_id
        if old == BookingStatus.RESCHEDULE_REQUESTED:
            ok = transitions.drop_reschedule(db, request, StatusActor.SYSTEM, Event.RESCHEDULE_EXPIRED)
        else:
            ok = transitions.move_request(db, request_id, old, BookingStatus.EXPIRED)
            if ok:
                transitions.move_slot(db, slot_id, (SlotStatus.HELD,), SlotStatus.AVAILABLE)
                transitions.record(db, request_id, old, BookingStatus.EXPIRED, StatusActor.SYSTEM, Event.EXPIRED)
        if not ok:
            db.rollback()
            continue
        db.commit()
        expired += 1
        logger.info("booking deadline expired request_id=%s from=%s", request_id, old.value)
    return expired
