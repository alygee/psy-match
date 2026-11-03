"""Общие атомарные шаги переходов заявки.

Каждый переход — условный UPDATE по ожидаемому статусу: при гонке или
повторном клике ровно одна операция проходит, остальные получают rowcount 0.
Вызывающий код делает commit/rollback.
"""

from collections.abc import Iterable
from datetime import datetime
from enum import Enum

from sqlalchemy import ColumnElement, update
from sqlalchemy.orm import Session

from app.models.admin_notification import AdminNotification
from app.models.booking_request import BookingRequest, BookingStatus, StatusActor
from app.models.slot import Slot, SlotStatus
from app.models.status_history import StatusHistory
from app.services import clock


class Event(str, Enum):
    REQUEST_CREATED = "request_created"
    PSYCHOLOGIST_CONFIRMED = "psychologist_confirmed"
    PSYCHOLOGIST_PROPOSED_TIME = "psychologist_proposed_time"
    PSYCHOLOGIST_DECLINED = "psychologist_declined"
    CLIENT_CONFIRMED = "client_confirmed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    RESCHEDULE_CONFIRMED = "reschedule_confirmed"
    RESCHEDULE_DECLINED = "reschedule_declined"
    RESCHEDULE_EXPIRED = "reschedule_expired"


ACTIVE_STATUSES = (
    BookingStatus.AWAITING_PSYCHOLOGIST,
    BookingStatus.AWAITING_CLIENT,
    BookingStatus.CONFIRMED,
    BookingStatus.RESCHEDULE_REQUESTED,
)

CLEAR_RESCHEDULE = {"pending_slot_id": None, "reschedule_initiator": None, "reschedule_deadline_at": None}


def record(
    db: Session,
    request_id: int,
    old: BookingStatus | None,
    new: BookingStatus,
    actor: StatusActor,
    event: Event,
) -> None:
    now = clock.now_utc()
    db.add(StatusHistory(request_id=request_id, from_status=old, to_status=new, actor=actor, changed_at=now))
    db.add(AdminNotification(request_id=request_id, event=event.value, created_at=now))


def move_request(
    db: Session,
    request_id: int,
    from_status: BookingStatus,
    to_status: BookingStatus,
    *conditions: ColumnElement[bool],
    **values: object,
) -> bool:
    result = db.execute(
        update(BookingRequest)
        .where(BookingRequest.id == request_id, BookingRequest.status == from_status, *conditions)
        .values(status=to_status, **values)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def move_slot(db: Session, slot_id: int, from_statuses: Iterable[SlotStatus], to_status: SlotStatus) -> bool:
    result = db.execute(
        update(Slot)
        .where(Slot.id == slot_id, Slot.status.in_(list(from_statuses)))
        .values(status=to_status, version=Slot.version + 1)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def hold_slot(db: Session, slot_id: int, psychologist_id: int, now: datetime) -> bool:
    result = db.execute(
        update(Slot)
        .where(
            Slot.id == slot_id,
            Slot.psychologist_id == psychologist_id,
            Slot.status == SlotStatus.AVAILABLE,
            Slot.starts_at > now,
        )
        .values(status=SlotStatus.HELD, version=Slot.version + 1)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def release_slot(db: Session, slot_id: int | None) -> None:
    if slot_id is not None:
        move_slot(db, slot_id, (SlotStatus.HELD, SlotStatus.CONFIRMED), SlotStatus.AVAILABLE)


def apply_reschedule(db: Session, request: BookingRequest, actor: StatusActor) -> bool:
    """Принимает перенос: новое время подтверждается, старое освобождается — одной транзакцией."""
    old_slot_id, new_slot_id = request.slot_id, request.pending_slot_id
    if new_slot_id is None:
        return False
    if not move_request(
        db,
        request.id,
        BookingStatus.RESCHEDULE_REQUESTED,
        BookingStatus.CONFIRMED,
        BookingRequest.reschedule_deadline_at > clock.now_utc(),
        slot_id=new_slot_id,
        **CLEAR_RESCHEDULE,
    ):
        return False
    if not move_slot(db, new_slot_id, (SlotStatus.HELD,), SlotStatus.CONFIRMED):
        return False
    move_slot(db, old_slot_id, (SlotStatus.CONFIRMED,), SlotStatus.AVAILABLE)
    record(db, request.id, BookingStatus.RESCHEDULE_REQUESTED, BookingStatus.CONFIRMED, actor, Event.RESCHEDULE_CONFIRMED)
    return True


def drop_reschedule(db: Session, request: BookingRequest, actor: StatusActor, event: Event) -> bool:
    """Отклоняет или снимает перенос: запись остаётся на прежнем времени."""
    pending = request.pending_slot_id
    if not move_request(
        db, request.id, BookingStatus.RESCHEDULE_REQUESTED, BookingStatus.CONFIRMED, **CLEAR_RESCHEDULE
    ):
        return False
    if pending is not None:
        move_slot(db, pending, (SlotStatus.HELD,), SlotStatus.AVAILABLE)
    record(db, request.id, BookingStatus.RESCHEDULE_REQUESTED, BookingStatus.CONFIRMED, actor, event)
    return True


def cancel(db: Session, request: BookingRequest, actor: StatusActor) -> bool:
    old = request.status
    if old not in ACTIVE_STATUSES:
        return False
    slot_id, pending = request.slot_id, request.pending_slot_id
    if not move_request(db, request.id, old, BookingStatus.CANCELLED, **CLEAR_RESCHEDULE):
        return False
    release_slot(db, slot_id)
    if pending is not None:
        move_slot(db, pending, (SlotStatus.HELD,), SlotStatus.AVAILABLE)
    record(db, request.id, old, BookingStatus.CANCELLED, actor, Event.CANCELLED)
    return True
