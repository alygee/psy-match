import json
from datetime import datetime, timedelta

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.telegram import TelegramClient, TelegramError
from app.jobs.deliver_notifications import deliver_notifications
from app.models.admin_notification import AdminNotification
from app.models.user import User
from app.services import clock
from app.services.notifications import MAX_ATTEMPTS, render_message
from tests.test_cancellation_reschedule import confirmed_booking
from tests.test_psychologist_booking_actions import (
    NOW,
    login,
    make_psychologist,
    make_slot,
)

CLIENT_NAME = "Мария"
CLIENT_EMAIL = "maria@example.org"
ADMIN_URL = "https://psy.example.ru/admin/requests"


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    current = [NOW]
    monkeypatch.setattr(clock, "now_utc", lambda: current[0])
    return current


class FakeSender:
    def __init__(self, fail_times: int = 0) -> None:
        self.messages: list[str] = []
        self.fail_times = fail_times

    def __call__(self, text: str) -> None:
        if self.fail_times > 0:
            self.fail_times -= 1
            raise TelegramError("Telegram API returned 502")
        self.messages.append(text)


def all_events(db: Session) -> list[str]:
    return list(db.scalars(select(AdminNotification.event).order_by(AdminNotification.id)))


def admin_login(client: TestClient, admin: User) -> None:
    client.cookies.clear()
    assert client.post(
        "/api/v1/auth/login", json={"email": admin.email, "password": "correct-password"}
    ).status_code == 200


def test_each_required_transition_enqueues_notification(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, _ = confirmed_booking(client, db_session, owner)
    client.post(f"/api/v1/booking-requests/manage/{token}/reschedule", json={"slot_id": make_slot(db_session, owner, 5).id})
    client.post(f"/api/v1/booking-requests/manage/{token}/cancel")

    events = all_events(db_session)
    for required in ("request_created", "psychologist_confirmed", "client_confirmed", "reschedule_requested", "cancelled"):
        assert required in events
    assert {row.request_id for row in db_session.scalars(select(AdminNotification))} == {request_id}


def test_telegram_message_contains_no_client_data_or_request_id(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, _, _ = confirmed_booking(client, db_session, owner)
    sender = FakeSender()

    sent = deliver_notifications(db_session, sender, admin_url=ADMIN_URL)

    assert sent == 3
    assert len(sender.messages) == 3
    for text in sender.messages:
        assert CLIENT_NAME not in text
        assert CLIENT_EMAIL not in text
        assert "Психолог owner" not in text
        assert str(request_id) not in text.replace(ADMIN_URL, "")
        assert ADMIN_URL in text
    for event in ("request_created", "cancelled", "reschedule_requested", "unknown_event"):
        assert render_message(event, ADMIN_URL)


def test_delivery_failure_is_retryable(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    client.post(
        "/api/v1/booking-requests",
        json={
            "slot_id": make_slot(db_session, owner, 1).id,
            "format": "online",
            "client_name": CLIENT_NAME,
            "contact_type": "email",
            "contact_value": CLIENT_EMAIL,
            "personal_data_consent": True,
        },
    )
    sender = FakeSender(fail_times=1)

    assert deliver_notifications(db_session, sender, admin_url=ADMIN_URL) == 0
    row = db_session.scalar(select(AdminNotification))
    assert (row.sent_at, row.attempts) == (None, 1)
    assert "502" in row.last_error
    assert CLIENT_EMAIL not in row.last_error

    # Повтор не раньше, чем через паузу.
    assert deliver_notifications(db_session, sender, admin_url=ADMIN_URL) == 0
    frozen_clock[0] = NOW + timedelta(minutes=5)
    assert deliver_notifications(db_session, sender, admin_url=ADMIN_URL) == 1
    db_session.expire_all()
    row = db_session.scalar(select(AdminNotification))
    assert row.sent_at is not None and row.attempts == 2 and row.last_error is None


def test_delivery_gives_up_after_max_attempts(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    client.post(
        "/api/v1/booking-requests",
        json={
            "slot_id": make_slot(db_session, owner, 1).id,
            "format": "online",
            "client_name": CLIENT_NAME,
            "contact_type": "email",
            "contact_value": CLIENT_EMAIL,
            "personal_data_consent": True,
        },
    )
    sender = FakeSender(fail_times=100)
    for minute in range(0, 60 * 24, 30):
        frozen_clock[0] = NOW + timedelta(minutes=minute)
        deliver_notifications(db_session, sender, admin_url=ADMIN_URL)

    db_session.expire_all()
    assert db_session.scalar(select(AdminNotification.attempts)) == MAX_ATTEMPTS


def test_notification_does_not_duplicate_on_worker_retry(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    confirmed_booking(client, db_session, owner)
    sender = FakeSender()

    deliver_notifications(db_session, sender, admin_url=ADMIN_URL)
    frozen_clock[0] = NOW + timedelta(hours=1)
    deliver_notifications(db_session, sender, admin_url=ADMIN_URL)

    assert len(sender.messages) == 3


def test_claimed_notification_is_skipped_by_parallel_worker(
    client: TestClient, db_session: Session
) -> None:
    owner = make_psychologist(db_session, "owner")
    client.post(
        "/api/v1/booking-requests",
        json={
            "slot_id": make_slot(db_session, owner, 1).id,
            "format": "online",
            "client_name": CLIENT_NAME,
            "contact_type": "email",
            "contact_value": CLIENT_EMAIL,
            "personal_data_consent": True,
        },
    )
    inner = FakeSender()

    def sender_with_parallel_worker(text: str) -> None:
        # Пока первый worker отправляет, второй запускается и не должен взять то же событие.
        assert deliver_notifications(db_session, inner, admin_url=ADMIN_URL) == 0
        inner(text)

    assert deliver_notifications(db_session, sender_with_parallel_worker, admin_url=ADMIN_URL) == 1
    assert len(inner.messages) == 1


def test_telegram_client_posts_to_bot_api() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    TelegramClient("123:secret", "-100500", transport=httpx.MockTransport(handler)).send("Привет")

    assert seen[0].url.path == "/bot123:secret/sendMessage"
    assert json.loads(seen[0].content) == {
        "chat_id": "-100500",
        "text": "Привет",
        "disable_web_page_preview": True,
    }


def test_telegram_client_raises_without_leaking_token() -> None:
    client = TelegramClient(
        "123:secret", "-100500", transport=httpx.MockTransport(lambda _: httpx.Response(502))
    )

    with pytest.raises(TelegramError) as error:
        client.send("Привет")
    assert "secret" not in str(error.value)


def test_admin_lists_requests_with_client_details(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, _, _ = confirmed_booking(client, db_session, owner)
    deliver_notifications(db_session, FakeSender(fail_times=1), admin_url=ADMIN_URL)

    login(client, owner)
    assert client.get("/api/v1/admin/booking-requests").status_code == 403
    admin_login(client, admin_user)
    items = client.get("/api/v1/admin/booking-requests").json()
    filtered = client.get("/api/v1/admin/booking-requests", params={"status": "cancelled"}).json()

    assert [item["id"] for item in items] == [request_id]
    assert items[0]["client_name"] == CLIENT_NAME
    assert items[0]["contact_value"] == CLIENT_EMAIL
    assert items[0]["psychologist_name"] == "Психолог owner"
    assert items[0]["status"] == "confirmed"
    assert items[0]["notification_failed"] is True
    assert filtered == []


def test_admin_test_notification_has_no_client_data(
    client: TestClient, db_session: Session, admin_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    sender = FakeSender()
    monkeypatch.setattr("app.api.routes.admin.get_telegram_sender", lambda: sender)
    admin_login(client, admin_user)

    response = client.post("/api/v1/admin/notifications/test")

    assert response.status_code == 200
    assert len(sender.messages) == 1
    assert "Тестовое уведомление" in sender.messages[0]


def test_admin_test_notification_reports_missing_configuration(
    client: TestClient, admin_user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.admin.get_telegram_sender", lambda: None)
    admin_login(client, admin_user)

    assert client.post("/api/v1/admin/notifications/test").status_code == 503
