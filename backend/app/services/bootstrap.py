from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.security.passwords import hash_password

MIN_PASSWORD_LENGTH = 12


def create_admin(db: Session, email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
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
