from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.booking_request import BookingStatus, str_enum


class StatusActor(str, Enum):
    CLIENT = "client"
    PSYCHOLOGIST = "psychologist"
    ADMIN = "admin"
    SYSTEM = "system"


class StatusHistory(Base):
    __tablename__ = "booking_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("booking_requests.id"), index=True)
    from_status: Mapped[BookingStatus | None] = mapped_column(str_enum(BookingStatus), nullable=True)
    to_status: Mapped[BookingStatus] = mapped_column(str_enum(BookingStatus))
    actor: Mapped[StatusActor] = mapped_column(str_enum(StatusActor))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
