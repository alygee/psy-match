"""Worker доставки уведомлений: `uv run python -m app.jobs.deliver_notifications` (cron раз в минуту)."""

import logging

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import SessionLocal
from app.integrations.telegram import get_telegram_sender
from app.services.notifications import Sender, deliver_pending

logger = logging.getLogger(__name__)


def admin_requests_url() -> str:
    return f"{get_settings().site_url.rstrip('/')}/admin/requests"


def deliver_notifications(db: Session, send: Sender, *, admin_url: str | None = None) -> int:
    return deliver_pending(db, send, admin_url=admin_url or admin_requests_url())


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    sender = get_telegram_sender()
    if sender is None:
        # Например, staging без бота: события копятся в outbox и уйдут после настройки.
        logger.warning("Telegram is not configured; notifications stay queued")
        return
    with SessionLocal() as db:
        count = deliver_notifications(db, sender)
    logger.info("delivered %s admin notifications", count)


if __name__ == "__main__":
    main()
