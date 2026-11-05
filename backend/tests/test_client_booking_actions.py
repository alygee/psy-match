from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.booking_request import BookingRequest, BookingStatus
from app.models.slot import Slot, SlotFormat, SlotStatus
from app.models.status_history import StatusActor, StatusHistory
from app.models.user import User
from app.services import clock
from tests.test_psychologist_booking_actions import (
    NOW,
    login,
    make_psychologist,
    make_slot,
)

EXACT_ADDRESS = "ул. Баумана, 1"
MEETING_URL = "https://telemost.example/j/123"


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    current = [NOW]
    monkeypatch.setattr(clock, "now_utc", lambda: current[0])
    return current


def offline_slot(db: Session, user: User, day: int) -> Slot:
    slot = make_slot(db, user, day)
    slot.format = SlotFormat.OFFLINE
    db.commit()
    return slot


def request_and_confirm(client: TestClient, db: Session, slot: Slot, owner: User) -> tuple[int, str]:
    created = client.post(
        "/api/v1/booking-requests",
        json={
            "slot_id": slot.id,
            "format": slot.format.value,
            "client_name": "Мария",
            "contact_type": "email",
            "contact_value": "maria@example.org",
            "personal_data_consent": True,
        },
    ).json()
    login(client, owner)
    assert client.post(f"/api/v1/psychologist/booking-requests/{created['request_id']}/confirm").status_code == 200
    client.cookies.clear()
    return created["request_id"], created["manage_token"]


def test_client_confirms_with_valid_token(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    slot = make_slot(db_session, owner, 1)
    request_id, token = request_and_confirm(client, db_session, slot, owner)

    response = client.post(f"/api/v1/booking-requests/manage/{token}/confirm")

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    db_session.expire_all()
    assert db_session.get(Slot, slot.id).status == SlotStatus.CONFIRMED
    last = db_session.scalars(
        select(StatusHistory).where(StatusHistory.request_id == request_id).order_by(StatusHistory.id.desc())
    ).first()
    assert (last.from_status, last.to_status, last.actor) == (
        BookingStatus.AWAITING_CLIENT,
        BookingStatus.CONFIRMED,
        StatusActor.CLIENT,
    )
    assert client.post(f"/api/v1/booking-requests/manage/{token}/confirm").status_code == 409


def test_client_cannot_confirm_before_psychologist(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    token = client.post(
        "/api/v1/booking-requests",
        json={
            "slot_id": make_slot(db_session, owner, 1).id,
            "format": "online",
            "client_name": "Мария",
            "contact_type": "email",
            "contact_value": "maria@example.org",
            "personal_data_consent": True,
        },
    ).json()["manage_token"]

    assert client.post(f"/api/v1/booking-requests/manage/{token}/confirm").status_code == 409


def test_invalid_token_reveals_no_booking_data(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_and_confirm(client, db_session, make_slot(db_session, owner, 1), owner)

    for response in (
        client.get("/api/v1/booking-requests/manage/not-a-real-token"),
        client.post("/api/v1/booking-requests/manage/not-a-real-token/confirm"),
    ):
        assert response.status_code == 404
        assert response.json() == {"detail": "Request not found"}


def test_confirmation_after_deadline_is_rejected(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    slot = make_slot(db_session, owner, 1)
    request_id, token = request_and_confirm(client, db_session, slot, owner)
    frozen_clock[0] = NOW + timedelta(hours=3)

    response = client.post(f"/api/v1/booking-requests/manage/{token}/confirm")

    assert response.status_code == 409
    db_session.expire_all()
    assert db_session.get(BookingRequest, request_id).status == BookingStatus.AWAITING_CLIENT
    assert db_session.get(Slot, slot.id).status == SlotStatus.HELD


def test_client_deadline_is_three_working_hours_after_psychologist_confirmation(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    slot = make_slot(db_session, owner, 1)
    frozen_clock[0] = datetime(2029, 12, 3, 15, 30, tzinfo=UTC)  # 18:30 МСК
    _, token = request_and_confirm(client, db_session, slot, owner)

    status = client.get(f"/api/v1/booking-requests/manage/{token}").json()

    # 1,5 ч до 20:00 + 1,5 ч с 08:00 следующего дня = 09:30 МСК.
    assert status["client_deadline_at"].startswith("2029-12-04T06:30:00")


def test_exact_address_and_meeting_url_hidden_until_confirmation(
    client: TestClient, db_session: Session
) -> None:
    owner = make_psychologist(db_session, "owner")
    online = make_slot(db_session, owner, 1)
    offline = offline_slot(db_session, owner, 2)
    online_id, online_token = request_and_confirm(client, db_session, online, owner)
    _, offline_token = request_and_confirm(client, db_session, offline, owner)
    login(client, owner)
    assert client.patch(
        f"/api/v1/psychologist/booking-requests/{online_id}/meeting-link",
        json={"meeting_url": MEETING_URL},
    ).status_code == 200
    client.cookies.clear()

    before_online = client.get(f"/api/v1/booking-requests/manage/{online_token}")
    before_offline = client.get(f"/api/v1/booking-requests/manage/{offline_token}")
    assert MEETING_URL not in before_online.text
    assert EXACT_ADDRESS not in before_offline.text

    client.post(f"/api/v1/booking-requests/manage/{online_token}/confirm")
    client.post(f"/api/v1/booking-requests/manage/{offline_token}/confirm")

    after_online = client.get(f"/api/v1/booking-requests/manage/{online_token}").json()
    after_offline = client.get(f"/api/v1/booking-requests/manage/{offline_token}").json()
    assert after_online["meeting_url"] == MEETING_URL
    assert after_online["exact_address"] is None
    assert after_offline["exact_address"] == EXACT_ADDRESS
    assert after_offline["meeting_url"] is None


def test_meeting_link_rules(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    other = make_psychologist(db_session, "other")
    request_id, _ = request_and_confirm(client, db_session, make_slot(db_session, owner, 1), owner)
    url = f"/api/v1/psychologist/booking-requests/{request_id}/meeting-link"

    login(client, other)
    assert client.patch(url, json={"meeting_url": MEETING_URL}).status_code == 404
    login(client, owner)
    assert client.patch(url, json={"meeting_url": "http://insecure.example"}).status_code == 422
    assert client.patch(url, json={"meeting_url": "javascript:alert(1)"}).status_code == 422
    response = client.patch(url, json={"meeting_url": MEETING_URL})
    assert response.status_code == 200
    assert response.json()["meeting_url"] == MEETING_URL
