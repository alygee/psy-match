from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.user import User


def login(client: TestClient, email: str, password: str) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200


def test_admin_can_invite_psychologist(
    client: TestClient, admin_user: User
) -> None:
    login(client, admin_user.email, "correct-password")

    response = client.post(
        "/api/v1/admin/psychologists",
        json={
            "email": "new@example.com",
            "display_name": "Анна Смирнова",
            "slug": "anna-smirnova",
            "price_rub": 3500,
            "formats": ["online", "offline"],
            "neighborhood": "Центр",
            "exact_address": "ул. Баумана, 1",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert response.json()["profile"]["slug"] == "anna-smirnova"
    assert response.json()["profile"]["status"] == "draft"
    assert response.json()["temporary_password"]


def test_psychologist_cannot_publish_profile(
    client: TestClient,
    db_session: Session,
    psychologist_user: User,
) -> None:
    db_session.add(
        PsychologistProfile(
            user_id=psychologist_user.id,
            slug="psychologist-profile",
            display_name="Психолог",
            price_rub=3000,
            formats=["online"],
            neighborhood="Центр",
            exact_address="Скрытый адрес",
            status=ProfileStatus.DRAFT,
        )
    )
    db_session.commit()
    login(client, psychologist_user.email, "psychologist-password")

    response = client.post(
        f"/api/v1/admin/psychologists/{psychologist_user.id}/publish"
    )

    assert response.status_code == 403


def test_unpublished_profile_is_not_public(
    client: TestClient,
    db_session: Session,
    psychologist_user: User,
) -> None:
    db_session.add(
        PsychologistProfile(
            user_id=psychologist_user.id,
            slug="draft-profile",
            display_name="Черновик",
            price_rub=3000,
            formats=["online"],
            neighborhood="Центр",
            exact_address="Скрытый адрес",
            status=ProfileStatus.DRAFT,
        )
    )
    db_session.commit()

    response = client.get("/api/v1/public/psychologists/draft-profile")

    assert response.status_code == 404


def test_login_rejects_invalid_password(
    client: TestClient, admin_user: User
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": admin_user.email, "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert "session" not in client.cookies
