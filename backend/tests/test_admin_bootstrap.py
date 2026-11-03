import pytest
from sqlalchemy.orm import Session

from app.models.user import UserRole
from app.security.passwords import verify_password
from app.services.bootstrap import create_admin


def test_create_admin_stores_a_hash_and_admin_role(db_session: Session) -> None:
    admin = create_admin(db_session, "owner@example.com", "long-enough-password")

    assert admin.email == "owner@example.com"
    assert admin.role == UserRole.ADMIN
    assert admin.password_hash != "long-enough-password"
    assert verify_password("long-enough-password", admin.password_hash)


def test_create_admin_rejects_duplicate_email(
    db_session: Session, admin_user
) -> None:
    with pytest.raises(ValueError, match="already exists"):
        create_admin(db_session, admin_user.email, "another-long-password")
