from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.slot import Slot, SlotFormat, SlotStatus
from app.models.user import User, UserRole
from app.security.passwords import hash_password

EXACT_ADDRESS = "ул. Баумана, д. 1, кабинет 7"


def make_psychologist(
    db: Session,
    slug: str,
    *,
    status: ProfileStatus = ProfileStatus.PUBLISHED,
    formats: list[str] | None = None,
) -> User:
    user = User(
        email=f"{slug}@example.com",
        password_hash=hash_password("psychologist-password"),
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
            bio="Работаю с тревогой.",
            price_rub=3500,
            formats=formats or ["online", "offline"],
            neighborhood="Центр, м. Кремлёвская",
            exact_address=EXACT_ADDRESS,
            status=status,
        )
    )
    db.commit()
    return user


def make_slot(
    db: Session,
    user: User,
    starts_at: str,
    *,
    fmt: SlotFormat = SlotFormat.ONLINE,
    status: SlotStatus = SlotStatus.AVAILABLE,
) -> Slot:
    start = datetime.fromisoformat(starts_at).astimezone(UTC)
    slot = Slot(
        psychologist_id=user.id,
        starts_at=start,
        ends_at=start.replace(hour=start.hour + 1),
        format=fmt,
        status=status,
    )
    db.add(slot)
    db.commit()
    return slot


def test_public_list_contains_published_only(client: TestClient, db_session: Session) -> None:
    make_psychologist(db_session, "published")
    make_psychologist(db_session, "draft", status=ProfileStatus.DRAFT)

    response = client.get("/api/v1/public/psychologists")

    assert response.status_code == 200
    assert [item["slug"] for item in response.json()] == ["published"]
    assert EXACT_ADDRESS not in response.text
    assert "example.com" not in response.text


def test_public_list_filters_by_format_and_time(client: TestClient, db_session: Session) -> None:
    online_only = make_psychologist(db_session, "online-only", formats=["online"])
    offline = make_psychologist(db_session, "offline", formats=["offline"])
    make_slot(db_session, online_only, "2030-01-01T10:00:00+03:00")
    make_slot(db_session, offline, "2030-01-05T10:00:00+03:00", fmt=SlotFormat.OFFLINE)

    by_format = client.get("/api/v1/public/psychologists", params={"format": "offline"})
    by_time = client.get(
        "/api/v1/public/psychologists",
        params={"from": "2030-01-01T00:00:00+03:00", "to": "2030-01-02T00:00:00+03:00"},
    )

    assert [item["slug"] for item in by_format.json()] == ["offline"]
    assert [item["slug"] for item in by_time.json()] == ["online-only"]
    assert by_time.json()[0]["next_available_at"].startswith("2030-01-01T07:00:00")


def test_public_profile_hides_exact_address(client: TestClient, db_session: Session) -> None:
    make_psychologist(db_session, "anna")

    response = client.get("/api/v1/public/psychologists/anna")

    assert response.status_code == 200
    assert response.json()["neighborhood"] == "Центр, м. Кремлёвская"
    assert "exact_address" not in response.json()
    assert EXACT_ADDRESS not in response.text
    assert "anna@example.com" not in response.text


def test_public_profile_has_available_slots(client: TestClient, db_session: Session) -> None:
    user = make_psychologist(db_session, "anna")
    available = make_slot(db_session, user, "2030-01-01T10:00:00+03:00")
    make_slot(db_session, user, "2030-01-02T10:00:00+03:00", status=SlotStatus.HELD)
    make_slot(db_session, user, "2020-01-02T10:00:00+03:00")

    response = client.get("/api/v1/public/psychologists/anna")

    slots = response.json()["slots"]
    assert [slot["id"] for slot in slots] == [available.id]
    assert set(slots[0]) == {"id", "starts_at", "ends_at", "format"}


def test_public_profile_draft_is_not_found(client: TestClient, db_session: Session) -> None:
    make_psychologist(db_session, "draft", status=ProfileStatus.DRAFT)

    assert client.get("/api/v1/public/psychologists/draft").status_code == 404
