from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.auth import LoginRequest, PasswordChangeRequest, UserResponse
from app.security.passwords import hash_password, verify_password
from app.security.sessions import get_current_user
from app.services.auth import authenticate

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse)
def login(
    data: LoginRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db_session)],
) -> User:
    result = authenticate(db, data.email, data.password)
    if result is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    user, token = result
    response.set_cookie(
        key="session",
        value=token,
        httponly=True,
        secure=get_settings().environment == "production",
        samesite="lax",
        path="/",
        max_age=30 * 24 * 60 * 60,
    )
    return user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: PasswordChangeRequest,
    db: Annotated[Session, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    user.password_hash = hash_password(data.new_password)
    user.requires_password_change = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
