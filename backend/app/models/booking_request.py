from datetime import datetime
from enum import Enum

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, false
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def str_enum(enum_cls: type[Enum]) -> SqlEnum:
    return SqlEnum(enum_cls, native_enum=False, values_callable=lambda items: [i.value for i in items])


class BookingStatus(str, Enum):
    AWAITING_PSYCHOLOGIST = "awaiting_psychologist"
    AWAITING_CLIENT = "awaiting_client"
    CONFIRMED = "confirmed"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    DECLINED = "declined"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class StatusActor(str, Enum):
    CLIENT = "client"
    PSYCHOLOGIST = "psychologist"
    ADMIN = "admin"
    SYSTEM = "system"


class ContactType(str, Enum):
    PHONE = "phone"
    EMAIL = "email"


class BookingRequest(Base):
    """Гостевая заявка. Сознательно без полей для свободного текста о причинах обращения."""

    __tablename__ = "booking_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    psychologist_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    slot_id: Mapped[int] = mapped_column(ForeignKey("slots.id"), index=True)
    format: Mapped[str] = mapped_column(String(16))
    client_name: Mapped[str] = mapped_column(String(120))
    contact_type: Mapped[ContactType] = mapped_column(str_enum(ContactType))
    contact_value: Mapped[str] = mapped_column(String(320))
    status: Mapped[BookingStatus] = mapped_column(str_enum(BookingStatus), index=True)
    psychologist_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    client_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    meeting_url: Mapped[str | None] = mapped_column(String(500))
    # Перенос подтверждённой записи: текущий slot_id остаётся подтверждённым,
    # pending_slot_id удерживается, пока вторая сторона не ответит.
    pending_slot_id: Mapped[int | None] = mapped_column(ForeignKey("slots.id"))
    reschedule_initiator: Mapped[StatusActor | None] = mapped_column(str_enum(StatusActor))
    reschedule_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    alternative_proposed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Момент, когда клиент дал согласие на обработку ПДн (доказательство согласия).
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
