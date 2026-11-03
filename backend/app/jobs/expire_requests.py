"""Периодическая задача: `uv run python -m app.jobs.expire_requests` (например, cron раз в минуту)."""

import logging

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.services.booking_actions import expire_overdue


def expire_requests(db: Session) -> int:
    return expire_overdue(db)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as db:
        count = expire_requests(db)
    logging.getLogger(__name__).info("expired %s booking requests", count)


if __name__ == "__main__":
    main()
