from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AdminNotification(Base):
    """Исходящее событие для администратора (outbox для Telegram).

    Намеренно содержит только тип события и id заявки: никаких данных клиента.
    Отправка и заполнение sent_at — задача Telegram-интеграции.
    """

    __tablename__ = "admin_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("booking_requests.id"), index=True)
    event: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Только текст ошибки Telegram API, без содержимого сообщения и данных клиента.
    last_error: Mapped[str | None] = mapped_column(String(300))
