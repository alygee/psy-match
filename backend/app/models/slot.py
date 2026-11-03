from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, Integer
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SlotFormat(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"


class SlotStatus(str, Enum):
    AVAILABLE = "available"
    HELD = "held"
    CONFIRMED = "confirmed"


class Slot(Base):
    __tablename__ = "slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    psychologist_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    format: Mapped[SlotFormat] = mapped_column(
        SqlEnum(
            SlotFormat,
            native_enum=False,
            values_callable=lambda items: [item.value for item in items],
        )
    )
    status: Mapped[SlotStatus] = mapped_column(
        SqlEnum(
            SlotStatus,
            native_enum=False,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=SlotStatus.AVAILABLE,
    )
    version: Mapped[int] = mapped_column(Integer, default=1)
