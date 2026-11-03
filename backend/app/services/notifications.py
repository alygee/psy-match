"""Доставка outbox-событий администратору.

Событие захватывается условным UPDATE (оптимистично по числу попыток), поэтому
параллельные или повторные запуски worker не отправляют его дважды. Доставка
«не менее одного раза»: если процесс упадёт между отправкой и отметкой sent_at,
возможен единичный повтор нейтрального сообщения — это допустимо.
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.integrations.telegram import TelegramError
from app.models.admin_notification import AdminNotification
from app.services import clock
from app.services.profiles import as_utc

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 10
BASE_RETRY_DELAY = timedelta(minutes=5)
MAX_RETRY_DELAY = timedelta(hours=1)

# Нейтральные тексты: без имени, контакта, специалиста и номера заявки.
MESSAGES = {
    "request_created": "Новая заявка на консультацию.",
    "psychologist_confirmed": "Психолог подтвердил время по заявке — нужно связаться с клиентом.",
    "psychologist_proposed_time": "Психолог предложил другое время — нужно связаться с клиентом.",
    "psychologist_declined": "Психолог отклонил заявку — нужно связаться с клиентом.",
    "client_confirmed": "Клиент подтвердил запись.",
    "expired": "Заявка закрыта по истечении срока ответа.",
    "cancelled": "Запись отменена.",
    "reschedule_requested": "Запрошен перенос записи.",
    "reschedule_confirmed": "Перенос записи подтверждён.",
    "reschedule_declined": "Перенос записи отклонён, запись остаётся на прежнем времени.",
    "reschedule_expired": "Предложение переноса истекло, запись остаётся на прежнем времени.",
}

Sender = Callable[[str], None]


def render_message(event: str, admin_url: str) -> str:
    title = MESSAGES.get(event, "Изменился статус заявки.")
    return f"{title}\nПодробности в защищённом кабинете: {admin_url}"


def retry_delay(attempts: int) -> timedelta:
    if attempts <= 0:
        return timedelta(0)
    return min(BASE_RETRY_DELAY * 2 ** (attempts - 1), MAX_RETRY_DELAY)


def _is_due(row: AdminNotification, now: datetime) -> bool:
    if row.last_attempt_at is None:
        return True
    return as_utc(row.last_attempt_at) + retry_delay(row.attempts) <= now


def _claim(db: Session, row: AdminNotification, now: datetime) -> bool:
    result = db.execute(
        update(AdminNotification)
        .where(
            AdminNotification.id == row.id,
            AdminNotification.sent_at.is_(None),
            AdminNotification.attempts == row.attempts,
        )
        .values(attempts=AdminNotification.attempts + 1, last_attempt_at=now)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return result.rowcount == 1


def deliver_pending(db: Session, send: Sender, *, admin_url: str, limit: int = 50) -> int:
    now = clock.now_utc()
    candidates = db.scalars(
        select(AdminNotification)
        .where(AdminNotification.sent_at.is_(None), AdminNotification.attempts < MAX_ATTEMPTS)
        .order_by(AdminNotification.id)
        .limit(limit)
    ).all()
    due = [(row.id, row.event) for row in candidates if _is_due(row, now)]
    snapshot = {row.id: row for row in candidates}
    delivered = 0
    for notification_id, event in due:
        if not _claim(db, snapshot[notification_id], now):
            continue
        try:
            send(render_message(event, admin_url))
        except TelegramError as exc:
            db.execute(
                update(AdminNotification)
                .where(AdminNotification.id == notification_id)
                .values(last_error=str(exc)[:300])
            )
            db.commit()
            logger.warning("admin notification failed id=%s", notification_id)
            continue
        db.execute(
            update(AdminNotification)
            .where(AdminNotification.id == notification_id)
            .values(sent_at=clock.now_utc(), last_error=None)
        )
        db.commit()
        delivered += 1
    db.expire_all()
    return delivered
