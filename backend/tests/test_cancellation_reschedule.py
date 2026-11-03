from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jobs.expire_requests import expire_requests
from app.models.admin_notification import AdminNotification
from app.models.booking_request import BookingRequest, BookingStatus
from app.models.slot import Slot, SlotStatus
from app.models.status_history import StatusActor, StatusHistory
from app.models.user import User
from app.services import clock
from tests.test_client_booking_actions import request_and_confirm
from tests.test_psychologist_booking_actions import (
    NOW,
    login,
    make_psychologist,
    make_slot,
)

CLIENT_NAME = "Мария"
CLIENT_EMAIL = "maria@example.org"


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    current = [NOW]
    monkeypatch.setattr(clock, "now_utc", lambda: current[0])
    return current


def confirmed_booking(client: TestClient, db: Session, owner: User, day: int = 1) -> tuple[int, str, Slot]:
    slot = make_slot(db, owner, day)
    request_id, token = request_and_confirm(client, db, slot, owner)
    assert client.post(f"/api/v1/booking-requests/manage/{token}/confirm").status_code == 200
    return request_id, token, slot


def slot_status(db: Session, slot_id: int) -> SlotStatus:
    db.expire_all()
    return db.get(Slot, slot_id).status


def request_status(db: Session, request_id: int) -> BookingStatus:
    db.expire_all()
    return db.get(BookingRequest, request_id).status


def events(db: Session, request_id: int) -> list[str]:
    return list(
        db.scalars(
            select(AdminNotification.event)
            .where(AdminNotification.request_id == request_id)
            .order_by(AdminNotification.id)
        )
    )


def last_history(db: Session, request_id: int) -> StatusHistory:
    return db.scalars(
        select(StatusHistory).where(StatusHistory.request_id == request_id).order_by(StatusHistory.id.desc())
    ).first()


# --- Отмена ---------------------------------------------------------------


def test_cancel_releases_confirmed_slot_and_changes_status(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, slot = confirmed_booking(client, db_session, owner)

    response = client.post(f"/api/v1/booking-requests/manage/{token}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert request_status(db_session, request_id) == BookingStatus.CANCELLED
    assert slot_status(db_session, slot.id) == SlotStatus.AVAILABLE
    history = last_history(db_session, request_id)
    assert (history.from_status, history.to_status, history.actor) == (
        BookingStatus.CONFIRMED,
        BookingStatus.CANCELLED,
        StatusActor.CLIENT,
    )
    assert client.post(f"/api/v1/booking-requests/manage/{token}/cancel").status_code == 409


def test_psychologist_and_admin_can_cancel(client: TestClient, db_session: Session, admin_user: User) -> None:
    owner = make_psychologist(db_session, "owner")
    first_id, _, first_slot = confirmed_booking(client, db_session, owner, day=1)
    second_id, _, second_slot = confirmed_booking(client, db_session, owner, day=2)

    login(client, owner)
    assert client.post(f"/api/v1/psychologist/booking-requests/{first_id}/cancel").status_code == 200
    client.cookies.clear()
    assert client.post(
        "/api/v1/auth/login", json={"email": admin_user.email, "password": "correct-password"}
    ).status_code == 200
    assert client.post(f"/api/v1/admin/booking-requests/{second_id}/cancel").status_code == 200

    assert last_history(db_session, first_id).actor == StatusActor.PSYCHOLOGIST
    assert last_history(db_session, second_id).actor == StatusActor.ADMIN
    assert slot_status(db_session, first_slot.id) == SlotStatus.AVAILABLE
    assert slot_status(db_session, second_slot.id) == SlotStatus.AVAILABLE


def test_other_psychologist_cannot_cancel(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    other = make_psychologist(db_session, "other")
    request_id, _, _ = confirmed_booking(client, db_session, owner)

    login(client, other)
    assert client.post(f"/api/v1/psychologist/booking-requests/{request_id}/cancel").status_code == 404
    assert request_status(db_session, request_id) == BookingStatus.CONFIRMED


def test_client_can_cancel_pending_request(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    slot = make_slot(db_session, owner, 1)
    _, token = request_and_confirm(client, db_session, slot, owner)  # awaiting_client

    assert client.post(f"/api/v1/booking-requests/manage/{token}/cancel").status_code == 200
    assert slot_status(db_session, slot.id) == SlotStatus.AVAILABLE


def test_cancel_creates_admin_notification_event(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, _ = confirmed_booking(client, db_session, owner)

    client.post(f"/api/v1/booking-requests/manage/{token}/cancel")

    assert events(db_session, request_id) == [
        "request_created",
        "psychologist_confirmed",
        "client_confirmed",
        "cancelled",
    ]
    rows = db_session.scalars(select(AdminNotification)).all()
    assert all(row.sent_at is None for row in rows)
    # В событии нет данных клиента — только тип и id заявки.
    columns = set(AdminNotification.__table__.columns.keys())
    assert columns == {
        "id", "request_id", "event", "created_at", "sent_at", "attempts", "last_attempt_at", "last_error",
    }


# --- Перенос, предложенный психологом ---------------------------------------


def test_reschedule_keeps_old_slot_until_new_time_confirmed(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, old_slot = confirmed_booking(client, db_session, owner)
    new_slot = make_slot(db_session, owner, 5)
    login(client, owner)

    response = client.post(
        f"/api/v1/psychologist/booking-requests/{request_id}/propose-time",
        json={"alternative_slot_id": new_slot.id},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "reschedule_requested"
    assert slot_status(db_session, old_slot.id) == SlotStatus.CONFIRMED
    assert slot_status(db_session, new_slot.id) == SlotStatus.HELD
    client.cookies.clear()
    status = client.get(f"/api/v1/booking-requests/manage/{token}").json()
    assert status["pending_slot"]["id"] == new_slot.id
    assert status["reschedule_initiator"] == "psychologist"

    confirm = client.post(f"/api/v1/booking-requests/manage/{token}/confirm")

    assert confirm.status_code == 200
    assert confirm.json()["status"] == "confirmed"
    assert confirm.json()["pending_slot"] is None
    assert slot_status(db_session, old_slot.id) == SlotStatus.AVAILABLE
    assert slot_status(db_session, new_slot.id) == SlotStatus.CONFIRMED
    assert db_session.get(BookingRequest, request_id).slot_id == new_slot.id


def test_reschedule_proposal_uses_atomic_slot_hold(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    first_id, _, _ = confirmed_booking(client, db_session, owner, day=1)
    second_id, _, _ = confirmed_booking(client, db_session, owner, day=2)
    target = make_slot(db_session, owner, 5)
    login(client, owner)

    url = "/api/v1/psychologist/booking-requests/{}/propose-time"
    assert client.post(url.format(first_id), json={"alternative_slot_id": target.id}).status_code == 200
    assert client.post(url.format(second_id), json={"alternative_slot_id": target.id}).status_code == 409
    assert request_status(db_session, second_id) == BookingStatus.CONFIRMED
    # Повторный перенос, пока предыдущий не завершён, запрещён.
    other = make_slot(db_session, owner, 6)
    assert client.post(url.format(first_id), json={"alternative_slot_id": other.id}).status_code == 409


def test_reschedule_expiry_keeps_original_booking(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, old_slot = confirmed_booking(client, db_session, owner)
    new_slot = make_slot(db_session, owner, 5)
    login(client, owner)
    client.post(
        f"/api/v1/psychologist/booking-requests/{request_id}/propose-time",
        json={"alternative_slot_id": new_slot.id},
    )
    frozen_clock[0] = NOW + timedelta(hours=3)

    assert expire_requests(db_session) == 1
    assert expire_requests(db_session) == 0

    assert request_status(db_session, request_id) == BookingStatus.CONFIRMED
    assert slot_status(db_session, old_slot.id) == SlotStatus.CONFIRMED
    assert slot_status(db_session, new_slot.id) == SlotStatus.AVAILABLE
    assert events(db_session, request_id)[-1] == "reschedule_expired"
    client.cookies.clear()
    assert client.post(f"/api/v1/booking-requests/manage/{token}/confirm").status_code == 409


def test_client_declines_reschedule_and_keeps_original(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, old_slot = confirmed_booking(client, db_session, owner)
    new_slot = make_slot(db_session, owner, 5)
    login(client, owner)
    client.post(
        f"/api/v1/psychologist/booking-requests/{request_id}/propose-time",
        json={"alternative_slot_id": new_slot.id},
    )
    client.cookies.clear()

    response = client.post(f"/api/v1/booking-requests/manage/{token}/decline-reschedule")

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    assert slot_status(db_session, old_slot.id) == SlotStatus.CONFIRMED
    assert slot_status(db_session, new_slot.id) == SlotStatus.AVAILABLE


# --- Перенос, запрошенный клиентом ------------------------------------------


def test_client_reschedule_waits_for_psychologist(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, old_slot = confirmed_booking(client, db_session, owner)
    new_slot = make_slot(db_session, owner, 5)

    response = client.post(
        f"/api/v1/booking-requests/manage/{token}/reschedule", json={"slot_id": new_slot.id}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "reschedule_requested"
    assert response.json()["reschedule_initiator"] == "client"
    assert slot_status(db_session, new_slot.id) == SlotStatus.HELD
    assert slot_status(db_session, old_slot.id) == SlotStatus.CONFIRMED
    # Клиент не может сам подтвердить собственный запрос переноса.
    assert client.post(f"/api/v1/booking-requests/manage/{token}/confirm").status_code == 409

    login(client, owner)
    accepted = client.post(f"/api/v1/psychologist/booking-requests/{request_id}/confirm")

    assert accepted.status_code == 200
    assert accepted.json()["status"] == "confirmed"
    assert slot_status(db_session, old_slot.id) == SlotStatus.AVAILABLE
    assert slot_status(db_session, new_slot.id) == SlotStatus.CONFIRMED


def test_psychologist_declines_client_reschedule(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, old_slot = confirmed_booking(client, db_session, owner)
    new_slot = make_slot(db_session, owner, 5)
    client.post(f"/api/v1/booking-requests/manage/{token}/reschedule", json={"slot_id": new_slot.id})
    login(client, owner)

    response = client.post(f"/api/v1/psychologist/booking-requests/{request_id}/decline")

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    assert slot_status(db_session, old_slot.id) == SlotStatus.CONFIRMED
    assert slot_status(db_session, new_slot.id) == SlotStatus.AVAILABLE


def test_client_reschedule_rejects_foreign_or_taken_slot(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    other = make_psychologist(db_session, "other")
    _, token, _ = confirmed_booking(client, db_session, owner)
    foreign = make_slot(db_session, other, 5)
    held = make_slot(db_session, owner, 6)
    held.status = SlotStatus.HELD
    db_session.commit()

    url = f"/api/v1/booking-requests/manage/{token}/reschedule"
    assert client.post(url, json={"slot_id": foreign.id}).status_code == 404
    assert client.post(url, json={"slot_id": held.id}).status_code == 409


def test_cancel_during_reschedule_releases_both_slots(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    _, token, old_slot = confirmed_booking(client, db_session, owner)
    new_slot = make_slot(db_session, owner, 5)
    client.post(f"/api/v1/booking-requests/manage/{token}/reschedule", json={"slot_id": new_slot.id})

    assert client.post(f"/api/v1/booking-requests/manage/{token}/cancel").status_code == 200

    assert slot_status(db_session, old_slot.id) == SlotStatus.AVAILABLE
    assert slot_status(db_session, new_slot.id) == SlotStatus.AVAILABLE


def test_reschedule_creates_admin_notification_event(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, _ = confirmed_booking(client, db_session, owner)
    new_slot = make_slot(db_session, owner, 5)

    client.post(f"/api/v1/booking-requests/manage/{token}/reschedule", json={"slot_id": new_slot.id})
    login(client, owner)
    client.post(f"/api/v1/psychologist/booking-requests/{request_id}/confirm")

    assert events(db_session, request_id)[-2:] == ["reschedule_requested", "reschedule_confirmed"]


def test_meeting_url_and_address_stay_visible_during_reschedule(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id, token, _ = confirmed_booking(client, db_session, owner)
    login(client, owner)
    client.patch(
        f"/api/v1/psychologist/booking-requests/{request_id}/meeting-link",
        json={"meeting_url": "https://telemost.example/j/1"},
    )
    client.cookies.clear()
    client.post(
        f"/api/v1/booking-requests/manage/{token}/reschedule",
        json={"slot_id": make_slot(db_session, owner, 5).id},
    )

    status = client.get(f"/api/v1/booking-requests/manage/{token}").json()

    assert status["meeting_url"] == "https://telemost.example/j/1"
    assert CLIENT_EMAIL not in str(status)
