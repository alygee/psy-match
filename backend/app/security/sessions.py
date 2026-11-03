from datetime import UTC, datetime
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models.user import User, UserRole
from app.models.user_session import UserSession
from app.security.tokens import hash_session_token


def get_current_user(
    session_token: Annotated[str | None, Cookie(alias="session")] = None,
    db: Session = Depends(get_db_session),
) -> User:
    if not session_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    saved_session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_session_token(session_token)
        )
    )
    if saved_session is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    expires_at = saved_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    user = db.get(User, saved_session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return user


def require_role(required_role: UserRole):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.requires_password_change:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Change your password first",
            )
        if user.role != required_role:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
        return user

    return dependency
