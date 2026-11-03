import secrets

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.integrations.telegram import TelegramError, get_telegram_sender
from app.models.booking_request import BookingStatus, StatusActor
from app.models.psychologist_profile import ProfileStatus, PsychologistProfile
from app.models.slot import Slot
from app.models.user import User, UserRole
from app.schemas.booking import AdminBookingResponse, PsychologistBookingResponse
from app.schemas.profile import (
    ProfileResponse,
    ProfileUpdateRequest,
    PsychologistInviteRequest,
)
from app.schemas.slot import SlotCreateRequest, SlotResponse, SlotUpdateRequest
from app.security.passwords import hash_password
from app.security.sessions import require_role
from app.services import admin_requests, booking_actions, media
from app.services.slots import create_slot, update_available_slot

router = APIRouter(prefix="/admin", tags=["admin"])
admin_required = require_role(UserRole.ADMIN)


@router.post("/psychologists", status_code=status.HTTP_201_CREATED)
def invite_psychologist(
    data: PsychologistInviteRequest,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> dict[str, object]:
    email = data.email.lower().strip()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Email is already registered")
    if db.scalar(select(PsychologistProfile.id).where(PsychologistProfile.slug == data.slug)):
        raise HTTPException(status_code=409, detail="Slug is already in use")

    temporary_password = secrets.token_urlsafe(18)
    user = User(
        email=email,
        password_hash=hash_password(temporary_password),
        role=UserRole.PSYCHOLOGIST,
        is_active=True,
        requires_password_change=True,
    )
    db.add(user)
    db.flush()
    profile = PsychologistProfile(
        user_id=user.id,
        slug=data.slug,
        display_name=data.display_name,
        price_rub=data.price_rub,
        formats=data.formats,
        neighborhood=data.neighborhood,
        exact_address=data.exact_address,
        status=ProfileStatus.DRAFT,
    )
    db.add(profile)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Account or slug already exists") from exc
    db.refresh(user)
    db.refresh(profile)
    profile_data = ProfileResponse.model_validate(profile).model_dump()
    profile_data["status"] = profile.status.value
    return {
        "id": user.id,
        "email": user.email,
        "temporary_password": temporary_password,
        "profile": profile_data,
    }


@router.get("/psychologists", response_model=list[ProfileResponse])
def list_psychologists(
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> list[PsychologistProfile]:
    return list(
        db.scalars(select(PsychologistProfile).order_by(PsychologistProfile.id)).all()
    )


@router.get("/psychologists/{user_id}", response_model=ProfileResponse)
def get_psychologist(
    user_id: int,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> PsychologistProfile:
    profile = db.scalar(
        select(PsychologistProfile).where(PsychologistProfile.user_id == user_id)
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@router.patch("/psychologists/{user_id}", response_model=ProfileResponse)
def update_psychologist(
    user_id: int,
    data: ProfileUpdateRequest,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> PsychologistProfile:
    profile = db.scalar(
        select(PsychologistProfile).where(PsychologistProfile.user_id == user_id)
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Slug is already in use") from exc
    db.refresh(profile)
    return profile


def _profile_or_404(db: Session, user_id: int) -> PsychologistProfile:
    profile = db.scalar(select(PsychologistProfile).where(PsychologistProfile.user_id == user_id))
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@router.post("/psychologists/{user_id}/photo", response_model=ProfileResponse)
def upload_psychologist_photo(
    user_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> PsychologistProfile:
    profile = _profile_or_404(db, user_id)
    data = file.file.read(media.MAX_UPLOAD_BYTES + 1)
    try:
        relative = media.save_photo(data)
    except media.InvalidImageError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    previous, profile.photo_path = profile.photo_path, relative
    db.commit()
    media.delete_photo(previous)
    db.refresh(profile)
    return profile


@router.delete("/psychologists/{user_id}/photo", response_model=ProfileResponse)
def delete_psychologist_photo(
    user_id: int,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> PsychologistProfile:
    profile = _profile_or_404(db, user_id)
    previous, profile.photo_path = profile.photo_path, None
    db.commit()
    media.delete_photo(previous)
    db.refresh(profile)
    return profile


@router.post("/psychologists/{user_id}/publish", response_model=ProfileResponse)
def publish_psychologist(
    user_id: int,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> PsychologistProfile:
    profile = db.scalar(
        select(PsychologistProfile).where(PsychologistProfile.user_id == user_id)
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    profile.status = ProfileStatus.PUBLISHED
    db.commit()
    db.refresh(profile)
    return profile


@router.get(
    "/psychologists/{user_id}/slots",
    response_model=list[SlotResponse],
)
def list_psychologist_slots(
    user_id: int,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> list[Slot]:
    return list(
        db.scalars(
            select(Slot)
            .where(Slot.psychologist_id == user_id)
            .order_by(Slot.starts_at)
        ).all()
    )


@router.post(
    "/psychologists/{user_id}/slots",
    response_model=SlotResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_psychologist_slot(
    user_id: int,
    data: SlotCreateRequest,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> Slot:
    return create_slot(db, user_id, data)


@router.patch("/slots/{slot_id}", response_model=SlotResponse)
def edit_slot(
    slot_id: int,
    data: SlotUpdateRequest,
    db: Session = Depends(get_db_session),
    _: User = Depends(admin_required),
) -> Slot:
    return update_available_slot(db, slot_id, data)


@router.post("/booking-requests/{request_id}/cancel", response_model=PsychologistBookingResponse)
def admin_cancel_booking_request(
    request_id: int,
    db: Session = Depends(get_db_session),
    _admin: User = Depends(admin_required),
) -> PsychologistBookingResponse:
    return booking_actions.cancel(db, request_id, StatusActor.ADMIN)


@router.get("/booking-requests", response_model=list[AdminBookingResponse])
def admin_list_booking_requests(
    status_filter: BookingStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db_session),
    _admin: User = Depends(admin_required),
) -> list[AdminBookingResponse]:
    return admin_requests.list_requests(db, status_filter)


@router.post("/notifications/test")
def send_test_notification(_admin: User = Depends(admin_required)) -> dict[str, bool]:
    sender = get_telegram_sender()
    if sender is None:
        raise HTTPException(status_code=503, detail="Telegram is not configured")
    try:
        sender("Тестовое уведомление платформы. Данные клиентов в уведомления не передаются.")
    except TelegramError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    return {"ok": True}
