from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.slot import Slot, SlotFormat, SlotStatus
from app.models.user import User, UserRole
from app.security.passwords import hash_password

STARTS_AT = "2030-01-01T10:00:00+03:00"
ENDS_AT = "2030-01-01T11:00:00+03:00"


def login(client: TestClient, email: str, password: str) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200


def make_slot(
    db_session: Session,
    psychologist_id: int,
    *,
    status: SlotStatus = SlotStatus.AVAILABLE,
    version: int = 1,
    starts_at: str = STARTS_AT,
    ends_at: str = ENDS_AT,
) -> Slot:
    slot = Slot(
        psychologist_id=psychologist_id,
        starts_at=datetime.fromisoformat(starts_at).astimezone(UTC),
        ends_at=datetime.fromisoformat(ends_at).astimezone(UTC),
        format=SlotFormat.ONLINE,
        status=status,
        version=version,
    )
    db_session.add(slot)
    db_session.commit()
    db_session.refresh(slot)
    return slot


def test_psychologist_sees_only_own_slots(
    client: TestClient,
    db_session: Session,
    psychologist_user: User,
) -> None:
    other = User(
        email="other@example.com",
        password_hash=hash_password("other-psychologist-password"),
        role=UserRole.PSYCHOLOGIST,
        is_active=True,
    )
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    own_slot = make_slot(db_session, psychologist_user.id)
    make_slot(db_session, other.id)
    login(client, psychologist_user.email, "psychologist-password")

    response = client.get("/api/v1/psychologist/slots")

    assert response.status_code == 200
    assert [slot["id"] for slot in response.json()] == [own_slot.id]


def test_psychologist_can_create_slot(
    client: TestClient,
    psychologist_user: User,
) -> None:
    login(client, psychologist_user.email, "psychologist-password")

    response = client.post(
        "/api/v1/psychologist/slots",
        json={"starts_at": STARTS_AT, "ends_at": ENDS_AT, "format": "offline"},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "available"
    assert response.json()["format"] == "offline"
    assert response.json()["version"] == 1


def test_admin_can_manage_available_slot(
    client: TestClient,
    admin_user: User,
    psychologist_user: User,
) -> None:
    login(client, admin_user.email, "correct-password")
    created = client.post(
        f"/api/v1/admin/psychologists/{psychologist_user.id}/slots",
        json={"starts_at": STARTS_AT, "ends_at": ENDS_AT, "format": "online"},
    )
    assert created.status_code == 201
    listed = client.get(
        f"/api/v1/admin/psychologists/{psychologist_user.id}/slots"
    )
    assert listed.status_code == 200
    assert [slot["id"] for slot in listed.json()] == [created.json()["id"]]

    response = client.patch(
        f"/api/v1/admin/slots/{created.json()['id']}",
        json={"starts_at": STARTS_AT, "ends_at": "2030-01-01T12:00:00+03:00", "format": "online", "version": 1},
    )

    assert response.status_code == 200
    assert response.json()["version"] == 2
    assert response.json()["ends_at"].startswith("2030-01-01T09:00:00")


def test_held_slot_cannot_be_edited(
    client: TestClient,
    db_session: Session,
    psychologist_user: User,
) -> None:
    slot = make_slot(db_session, psychologist_user.id, status=SlotStatus.HELD)
    login(client, psychologist_user.email, "psychologist-password")

    response = client.patch(
        f"/api/v1/psychologist/slots/{slot.id}",
        json={"starts_at": STARTS_AT, "ends_at": "2030-01-01T12:00:00+03:00", "format": "online", "version": 1},
    )

    assert response.status_code == 409


def test_stale_slot_version_returns_conflict(
    client: TestClient,
    db_session: Session,
    psychologist_user: User,
) -> None:
    slot = make_slot(db_session, psychologist_user.id)
    login(client, psychologist_user.email, "psychologist-password")

    response = client.patch(
        f"/api/v1/psychologist/slots/{slot.id}",
        json={"starts_at": STARTS_AT, "ends_at": "2030-01-01T12:00:00+03:00", "format": "online", "version": 2},
    )

    assert response.status_code == 409


def test_slot_cannot_be_moved_over_another_slot(
    client: TestClient,
    db_session: Session,
    psychologist_user: User,
) -> None:
    slot = make_slot(db_session, psychologist_user.id)
    make_slot(
        db_session,
        psychologist_user.id,
        starts_at="2030-01-01T11:00:00+03:00",
        ends_at="2030-01-01T12:00:00+03:00",
    )
    login(client, psychologist_user.email, "psychologist-password")

    response = client.patch(
        f"/api/v1/psychologist/slots/{slot.id}",
        json={
            "starts_at": STARTS_AT,
            "ends_at": "2030-01-01T12:00:00+03:00",
            "format": "online",
            "version": 1,
        },
    )

    assert response.status_code == 409
