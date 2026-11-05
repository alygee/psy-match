from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jobs.expire_requests import expire_requests
from app.models.booking_request import BookingRequest, BookingStatus
from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.slot import Slot, SlotFormat, SlotStatus
from app.models.status_history import StatusActor, StatusHistory
from app.models.user import User, UserRole
from app.security.passwords import hash_password
from app.services import clock

PASSWORD = "psychologist-password"
CLIENT_EMAIL = "maria.client@example.org"
# 10:00 по Москве — внутри рабочего окна.
NOW = datetime(2029, 12, 3, 7, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    current = [NOW]
    monkeypatch.setattr(clock, "now_utc", lambda: current[0])
    return current


def make_psychologist(db: Session, slug: str) -> User:
    user = User(
        email=f"{slug}@example.com",
        password_hash=hash_password(PASSWORD),
        role=UserRole.PSYCHOLOGIST,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(
        PsychologistProfile(
            user_id=user.id,
            slug=slug,
            display_name=f"Психолог {slug}",
            bio="",
            price_rub=3000,
            formats=["online"],
            neighborhood="Центр",
            exact_address="ул. Баумана, 1",
            status=ProfileStatus.PUBLISHED,
        )
    )
    db.commit()
    return user


def make_slot(db: Session, user: User, day: int) -> Slot:
    starts_at = datetime(2030, 1, day, 7, tzinfo=UTC)
    slot = Slot(
        psychologist_id=user.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=1),
        format=SlotFormat.ONLINE,
        status=SlotStatus.AVAILABLE,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


def create_request(client: TestClient, slot: Slot) -> int:
    response = client.post(
        "/api/v1/booking-requests",
        json={
            "slot_id": slot.id,
            "format": "online",
            "client_name": "Мария",
            "contact_type": "email",
            "contact_value": CLIENT_EMAIL,
            "personal_data_consent": True,
        },
    )
    assert response.status_code == 201
    return response.json()["request_id"]


def login(client: TestClient, user: User) -> None:
    assert client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD}
    ).status_code == 200


def slot_status(db: Session, slot_id: int) -> SlotStatus:
    db.expire_all()
    return db.get(Slot, slot_id).status


def test_request_visible_only_to_assigned_psychologist(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    other = make_psychologist(db_session, "other")
    request_id = create_request(client, make_slot(db_session, owner, 1))

    login(client, other)
    assert client.get("/api/v1/psychologist/booking-requests").json() == []
    assert client.post(f"/api/v1/psychologist/booking-requests/{request_id}/confirm").status_code == 404

    login(client, owner)
    items = client.get("/api/v1/psychologist/booking-requests").json()
    assert [item["id"] for item in items] == [request_id]
    assert items[0]["client_name"] == "Мария"
    assert items[0]["status"] == "awaiting_psychologist"
    assert items[0]["psychologist_deadline_at"].startswith("2029-12-03T10:00:00")
    # Клиенту пишет администратор: контакт психологу не отдаётся.
    assert CLIENT_EMAIL not in str(items)


def test_requests_require_psychologist_login(client: TestClient) -> None:
    assert client.get("/api/v1/psychologist/booking-requests").status_code == 401


def test_confirm_moves_request_to_waiting_client(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    slot = make_slot(db_session, owner, 1)
    request_id = create_request(client, slot)
    login(client, owner)

    response = client.post(f"/api/v1/psychologist/booking-requests/{request_id}/confirm")

    assert response.status_code == 200
    assert response.json()["status"] == "awaiting_client"
    assert response.json()["client_deadline_at"].startswith("2029-12-03T10:00:00")
    assert slot_status(db_session, slot.id) == SlotStatus.HELD
    repeat = client.post(f"/api/v1/psychologist/booking-requests/{request_id}/confirm")
    assert repeat.status_code == 409
    history = db_session.scalars(
        select(StatusHistory).where(StatusHistory.request_id == request_id).order_by(StatusHistory.id)
    ).all()
    assert [(h.to_status, h.actor) for h in history] == [
        (BookingStatus.AWAITING_PSYCHOLOGIST, StatusActor.CLIENT),
        (BookingStatus.AWAITING_CLIENT, StatusActor.PSYCHOLOGIST),
    ]


def test_proposal_releases_original_and_holds_alternative(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    original = make_slot(db_session, owner, 1)
    alternative = make_slot(db_session, owner, 2)
    request_id = create_request(client, original)
    login(client, owner)

    response = client.post(
        f"/api/v1/psychologist/booking-requests/{request_id}/propose-time",
        json={"alternative_slot_id": alternative.id},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "awaiting_client"
    assert response.json()["alternative_proposed"] is True
    assert response.json()["slot"]["id"] == alternative.id
    assert slot_status(db_session, original.id) == SlotStatus.AVAILABLE
    assert slot_status(db_session, alternative.id) == SlotStatus.HELD


def test_proposal_rejects_unavailable_or_foreign_slot(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    other = make_psychologist(db_session, "other")
    original = make_slot(db_session, owner, 1)
    foreign = make_slot(db_session, other, 2)
    held = make_slot(db_session, owner, 3)
    held.status = SlotStatus.HELD
    db_session.commit()
    request_id = create_request(client, original)
    login(client, owner)

    for slot_id, code in ((foreign.id, 404), (held.id, 409)):
        response = client.post(
            f"/api/v1/psychologist/booking-requests/{request_id}/propose-time",
            json={"alternative_slot_id": slot_id},
        )
        assert response.status_code == code
    assert slot_status(db_session, original.id) == SlotStatus.HELD
    assert db_session.get(BookingRequest, request_id).status == BookingStatus.AWAITING_PSYCHOLOGIST


def test_decline_releases_slot(client: TestClient, db_session: Session) -> None:
    owner = make_psychologist(db_session, "owner")
    slot = make_slot(db_session, owner, 1)
    request_id = create_request(client, slot)
    login(client, owner)

    response = client.post(f"/api/v1/psychologist/booking-requests/{request_id}/decline")

    assert response.status_code == 200
    assert response.json()["status"] == "declined"
    assert slot_status(db_session, slot.id) == SlotStatus.AVAILABLE


def test_action_after_deadline_is_rejected(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    request_id = create_request(client, make_slot(db_session, owner, 1))
    login(client, owner)
    frozen_clock[0] = NOW + timedelta(hours=3, minutes=1)

    response = client.post(f"/api/v1/psychologist/booking-requests/{request_id}/confirm")

    assert response.status_code == 409


def test_deadline_pauses_at_2000_and_resumes_at_0800(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    frozen_clock[0] = datetime(2029, 12, 3, 16, 0, tzinfo=UTC)  # 19:00 МСК
    request_id = create_request(client, make_slot(db_session, owner, 1))
    login(client, owner)

    items = client.get("/api/v1/psychologist/booking-requests").json()
    assert items[0]["psychologist_deadline_at"].startswith("2029-12-04T07:00:00")  # 10:00 МСК

    frozen_clock[0] = datetime(2029, 12, 4, 5, 30, tzinfo=UTC)  # 08:30 МСК
    confirm = client.post(f"/api/v1/psychologist/booking-requests/{request_id}/confirm")
    assert confirm.status_code == 200
    assert confirm.json()["client_deadline_at"].startswith("2029-12-04T08:30:00")  # 11:30 МСК


def test_expired_request_releases_slot_once(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    slot = make_slot(db_session, owner, 1)
    request_id = create_request(client, slot)

    assert expire_requests(db_session) == 0
    frozen_clock[0] = NOW + timedelta(hours=3)
    assert expire_requests(db_session) == 1
    assert expire_requests(db_session) == 0

    db_session.expire_all()
    assert db_session.get(BookingRequest, request_id).status == BookingStatus.EXPIRED
    assert slot_status(db_session, slot.id) == SlotStatus.AVAILABLE
    expired_rows = db_session.scalars(
        select(StatusHistory).where(StatusHistory.to_status == BookingStatus.EXPIRED)
    ).all()
    assert [(h.actor, h.from_status) for h in expired_rows] == [
        (StatusActor.SYSTEM, BookingStatus.AWAITING_PSYCHOLOGIST)
    ]


def test_expire_does_not_release_slot_reused_by_new_request(
    client: TestClient, db_session: Session, frozen_clock: list[datetime]
) -> None:
    owner = make_psychologist(db_session, "owner")
    original = make_slot(db_session, owner, 1)
    alternative = make_slot(db_session, owner, 2)
    first = create_request(client, original)
    login(client, owner)
    client.post(
        f"/api/v1/psychologist/booking-requests/{first}/propose-time",
        json={"alternative_slot_id": alternative.id},
    )
    second = create_request(client, original)  # освобождённый исходный слот взял другой клиент
    frozen_clock[0] = NOW + timedelta(hours=1)
    client.post(f"/api/v1/psychologist/booking-requests/{second}/confirm")

    frozen_clock[0] = NOW + timedelta(hours=3, minutes=30)
    assert expire_requests(db_session) == 1  # истекает только первая (ждала клиента с 10:00)

    assert slot_status(db_session, alternative.id) == SlotStatus.AVAILABLE
    assert slot_status(db_session, original.id) == SlotStatus.HELD
    assert db_session.get(BookingRequest, second).status == BookingStatus.AWAITING_CLIENT
