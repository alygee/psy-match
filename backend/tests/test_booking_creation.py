import logging
import os
import threading
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.models.booking_request import BookingRequest, BookingStatus
from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.request_token import RequestToken
from app.models.slot import Slot, SlotFormat, SlotStatus
from app.models.status_history import StatusHistory
from app.models.user import User, UserRole
from app.schemas.booking import BookingCreateRequest
from app.security.passwords import hash_password
from app.security.tokens import hash_session_token
from app.services.bookings import create_booking_request

CLIENT_NAME = "Мария Тестовая"
CLIENT_EMAIL = "maria.client@example.org"


def seed(db: Session, *, slot_format: SlotFormat = SlotFormat.ONLINE, published: bool = True) -> Slot:
    user = User(
        email=f"psy-{datetime.now().timestamp()}@example.com",
        password_hash=hash_password("psychologist-password"),
        role=UserRole.PSYCHOLOGIST,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(
        PsychologistProfile(
            user_id=user.id,
            slug=f"anna-{user.id}",
            display_name="Анна Смирнова",
            bio="",
            price_rub=3500,
            formats=["online", "offline"],
            neighborhood="Центр",
            exact_address="ул. Баумана, 1",
            status=ProfileStatus.PUBLISHED if published else ProfileStatus.DRAFT,
        )
    )
    starts_at = datetime(2030, 1, 1, 7, tzinfo=UTC)
    slot = Slot(
        psychologist_id=user.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=1),
        format=slot_format,
        status=SlotStatus.AVAILABLE,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


def payload(slot: Slot, **overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "slot_id": slot.id,
        "format": slot.format.value,
        "client_name": CLIENT_NAME,
        "contact_type": "email",
        "contact_value": CLIENT_EMAIL,
        "personal_data_consent": True,
    }
    data.update(overrides)
    return data


def test_guest_can_request_available_slot(client: TestClient, db_session: Session) -> None:
    slot = seed(db_session)

    response = client.post("/api/v1/booking-requests", json=payload(slot))

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"request_id", "status", "manage_token"}
    assert body["status"] == "awaiting_psychologist"
    db_session.expire_all()
    assert db_session.get(Slot, slot.id).status == SlotStatus.HELD
    request = db_session.scalar(select(BookingRequest))
    assert request.client_name == CLIENT_NAME
    assert request.psychologist_deadline_at is not None
    token = db_session.scalar(select(RequestToken))
    assert token.token_hash == hash_session_token(body["manage_token"])
    assert body["manage_token"] not in token.token_hash
    history = db_session.scalars(select(StatusHistory)).all()
    assert [(h.from_status, h.to_status) for h in history] == [(None, BookingStatus.AWAITING_PSYCHOLOGIST)]


def test_held_slot_disappears_from_public_profile(client: TestClient, db_session: Session) -> None:
    slot = seed(db_session)
    client.post("/api/v1/booking-requests", json=payload(slot))

    profile = client.get("/api/v1/public/psychologists/anna-1").json()

    assert profile["slots"] == []


@pytest.mark.parametrize(
    ("contact_type", "contact_value"),
    [("email", "+7 917 123-45-67"), ("phone", CLIENT_EMAIL), ("phone", "123"), ("telegram", "@maria")],
)
def test_contact_type_requires_matching_value(
    client: TestClient, db_session: Session, contact_type: str, contact_value: str
) -> None:
    slot = seed(db_session)

    response = client.post(
        "/api/v1/booking-requests",
        json=payload(slot, contact_type=contact_type, contact_value=contact_value),
    )

    assert response.status_code == 422
    assert db_session.scalar(select(BookingRequest)) is None


def test_phone_is_normalized(client: TestClient, db_session: Session) -> None:
    slot = seed(db_session)

    response = client.post(
        "/api/v1/booking-requests",
        json=payload(slot, contact_type="phone", contact_value="8 (917) 123-45-67"),
    )

    assert response.status_code == 201
    assert db_session.scalar(select(BookingRequest.contact_value)) == "+79171234567"


def test_request_does_not_store_free_text(client: TestClient, db_session: Session) -> None:
    slot = seed(db_session)

    response = client.post(
        "/api/v1/booking-requests",
        json=payload(slot, message="У меня бессонница и тревога"),
    )

    assert response.status_code == 422
    columns = {c["name"] for c in inspect(db_session.get_bind()).get_columns("booking_requests")}
    assert not columns & {"message", "comment", "reason", "notes", "description"}


def test_request_format_must_match_slot(client: TestClient, db_session: Session) -> None:
    slot = seed(db_session, slot_format=SlotFormat.ONLINE)

    response = client.post("/api/v1/booking-requests", json=payload(slot, format="offline"))

    assert response.status_code == 422


def test_draft_profile_slot_cannot_be_requested(client: TestClient, db_session: Session) -> None:
    slot = seed(db_session, published=False)

    response = client.post("/api/v1/booking-requests", json=payload(slot))

    assert response.status_code == 404


def test_second_request_gets_conflict_with_available_slots(
    client: TestClient, db_session: Session
) -> None:
    slot = seed(db_session)
    other = Slot(
        psychologist_id=slot.psychologist_id,
        starts_at=datetime(2030, 1, 2, 7, tzinfo=UTC),
        ends_at=datetime(2030, 1, 2, 8, tzinfo=UTC),
        format=SlotFormat.ONLINE,
        status=SlotStatus.AVAILABLE,
    )
    db_session.add(other)
    db_session.commit()
    assert client.post("/api/v1/booking-requests", json=payload(slot)).status_code == 201

    response = client.post(
        "/api/v1/booking-requests",
        json=payload(slot, client_name="Другой клиент", contact_value="other@example.org"),
    )

    assert response.status_code == 409
    detail = response.json()["detail"]
    assert "Анна" not in str(detail) and CLIENT_EMAIL not in str(detail)
    assert [s["id"] for s in detail["available_slots"]] == [other.id]


def test_request_hides_pii_from_response_url_and_logs(
    client: TestClient, db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    slot = seed(db_session)
    caplog.set_level(logging.DEBUG)

    response = client.post("/api/v1/booking-requests", json=payload(slot))

    assert response.status_code == 201
    assert CLIENT_NAME not in response.text and CLIENT_EMAIL not in response.text
    assert CLIENT_EMAIL not in str(response.url) and CLIENT_EMAIL not in response.headers.get("location", "")
    assert CLIENT_NAME not in caplog.text and CLIENT_EMAIL not in caplog.text

    status = client.get(f"/api/v1/booking-requests/manage/{response.json()['manage_token']}")
    assert status.status_code == 200
    assert status.json()["status"] == "awaiting_psychologist"
    assert CLIENT_EMAIL not in status.text and "Баумана" not in status.text


def test_unknown_manage_token_is_not_found(client: TestClient) -> None:
    assert client.get("/api/v1/booking-requests/manage/unknown-token").status_code == 404


@pytest.fixture
def concurrent_sessions(tmp_path: Path) -> Generator[sessionmaker[Session], None, None]:
    """Отдельные соединения на каждый поток. TEST_DATABASE_URL позволяет прогнать гонку на PostgreSQL."""
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'race.db'}"
    engine = create_engine(url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_two_concurrent_requests_only_hold_slot_once(concurrent_sessions: sessionmaker[Session]) -> None:
    with concurrent_sessions() as db:
        slot = seed(db)
        slot_id = slot.id
    attempts = 8
    barrier = threading.Barrier(attempts)
    outcomes: list[int] = []
    lock = threading.Lock()

    def attempt(index: int) -> None:
        data = BookingCreateRequest(
            slot_id=slot_id,
            format="online",
            client_name=f"Клиент {index}",
            contact_type="email",
            contact_value=f"client{index}@example.org",
            personal_data_consent=True,
        )
        with concurrent_sessions() as db:
            barrier.wait()
            try:
                create_booking_request(db, data)
                code = 201
            except HTTPException as exc:
                code = exc.status_code
        with lock:
            outcomes.append(code)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(attempts)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == [201] + [409] * (attempts - 1)
    with concurrent_sessions() as db:
        assert len(db.scalars(select(BookingRequest)).all()) == 1
        assert db.get(Slot, slot_id).status == SlotStatus.HELD


def test_two_concurrent_reschedules_only_hold_target_once(concurrent_sessions: sessionmaker[Session]) -> None:
    from app.models.booking_request import ContactType
    from app.models.request_token import RequestToken as Token
    from app.services.bookings import client_reschedule

    attempts = 6
    with concurrent_sessions() as db:
        first = seed(db)
        psychologist_id = first.psychologist_id
        tokens: list[str] = []
        for index in range(attempts):
            starts_at = datetime(2030, 2, index + 1, 7, tzinfo=UTC)
            slot = Slot(
                psychologist_id=psychologist_id,
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=1),
                format=SlotFormat.ONLINE,
                status=SlotStatus.CONFIRMED,
            )
            db.add(slot)
            db.flush()
            request = BookingRequest(
                psychologist_id=psychologist_id,
                slot_id=slot.id,
                format="online",
                client_name=f"Клиент {index}",
                contact_type=ContactType.EMAIL,
                contact_value=f"c{index}@example.org",
                status=BookingStatus.CONFIRMED,
                created_at=datetime.now(UTC),
            )
            db.add(request)
            db.flush()
            token = f"race-token-{index}"
            db.add(Token(request_id=request.id, token_hash=hash_session_token(token), created_at=datetime.now(UTC)))
            tokens.append(token)
        db.commit()
        target_id = first.id
    barrier = threading.Barrier(attempts)
    outcomes: list[int] = []
    lock = threading.Lock()

    def attempt(token: str) -> None:
        with concurrent_sessions() as db:
            barrier.wait()
            try:
                client_reschedule(db, token, target_id)
                code = 200
            except HTTPException as exc:
                code = exc.status_code
        with lock:
            outcomes.append(code)

    threads = [threading.Thread(target=attempt, args=(token,)) for token in tokens]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == [200] + [409] * (attempts - 1)
    with concurrent_sessions() as db:
        statuses = db.scalars(select(BookingRequest.status)).all()
        assert sorted(s.value for s in statuses) == ["confirmed"] * (attempts - 1) + ["reschedule_requested"]
        assert db.get(Slot, target_id).status == SlotStatus.HELD


@pytest.mark.parametrize("consent", [False, None, "yes"])
def test_request_requires_personal_data_consent(client: TestClient, db_session: Session, consent: object) -> None:
    slot = seed(db_session)
    data = payload(slot)
    if consent is None:
        data.pop("personal_data_consent")
    else:
        data["personal_data_consent"] = consent

    response = client.post("/api/v1/booking-requests", json=data)

    assert response.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(BookingRequest)) == 0


def test_request_stores_consent_time(client: TestClient, db_session: Session) -> None:
    slot = seed(db_session)

    response = client.post("/api/v1/booking-requests", json=payload(slot))

    assert response.status_code == 201
    request = db_session.get(BookingRequest, response.json()["request_id"])
    assert request is not None and request.consent_at is not None
