from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.security.passwords import hash_password


def create_admin(db: Session, email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters")
    if db.scalar(select(User.id).where(User.email == normalized_email)):
        raise ValueError("An account with this email already exists")

    admin = User(
        email=normalized_email,
        password_hash=hash_password(password),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin
