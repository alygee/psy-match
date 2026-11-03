from fastapi.testclient import TestClient

from app.models.user import User


def test_invitation_password_is_replaced_after_first_login(
    client: TestClient, admin_user: User
) -> None:
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": admin_user.email, "password": "correct-password"},
    )
    assert admin_login.status_code == 200

    invitation = client.post(
        "/api/v1/admin/psychologists",
        json={
            "email": "new-psychologist@example.com",
            "display_name": "Новый специалист",
            "slug": "new-specialist",
            "price_rub": 3500,
            "formats": ["online"],
            "neighborhood": "Центр",
            "exact_address": "ул. Баумана, 1",
        },
    )
    temporary_password = invitation.json()["temporary_password"]

    first_login = client.post(
        "/api/v1/auth/login",
        json={"email": "new-psychologist@example.com", "password": temporary_password},
    )
    assert first_login.status_code == 200
    assert first_login.json()["requires_password_change"] is True

    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": temporary_password, "new_password": "a-new-secure-password"},
    )
    assert changed.status_code == 204

    old_password_login = client.post(
        "/api/v1/auth/login",
        json={"email": "new-psychologist@example.com", "password": temporary_password},
    )
    new_password_login = client.post(
        "/api/v1/auth/login",
        json={"email": "new-psychologist@example.com", "password": "a-new-secure-password"},
    )

    assert old_password_login.status_code == 401
    assert new_password_login.status_code == 200
    assert new_password_login.json()["requires_password_change"] is False
