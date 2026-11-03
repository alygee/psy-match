from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.schemas.booking import (
    BookingCreatedResponse,
    BookingCreateRequest,
    BookingStatusResponse,
    RescheduleRequest,
)
from app.services import bookings

router = APIRouter(prefix="/booking-requests", tags=["booking"])


@router.post("", status_code=201, response_model=BookingCreatedResponse)
def create_booking_request(
    data: BookingCreateRequest,
    db: Session = Depends(get_db_session),
) -> BookingCreatedResponse:
    request, token = bookings.create_booking_request(db, data)
    return BookingCreatedResponse(request_id=request.id, status=request.status.value, manage_token=token)


@router.get("/manage/{token}", response_model=BookingStatusResponse)
def get_booking_request_status(
    token: str,
    db: Session = Depends(get_db_session),
) -> BookingStatusResponse:
    status = bookings.get_request_status(db, token)
    if status is None:
        raise HTTPException(status_code=404, detail="Request not found")
    return status


@router.post("/manage/{token}/confirm", response_model=BookingStatusResponse)
def confirm_booking_by_client(
    token: str,
    db: Session = Depends(get_db_session),
) -> BookingStatusResponse:
    return bookings.client_confirm(db, token)


@router.post("/manage/{token}/cancel", response_model=BookingStatusResponse)
def cancel_booking_by_client(token: str, db: Session = Depends(get_db_session)) -> BookingStatusResponse:
    return bookings.client_cancel(db, token)


@router.post("/manage/{token}/reschedule", response_model=BookingStatusResponse)
def reschedule_booking_by_client(
    token: str,
    data: RescheduleRequest,
    db: Session = Depends(get_db_session),
) -> BookingStatusResponse:
    return bookings.client_reschedule(db, token, data.slot_id)


@router.post("/manage/{token}/decline-reschedule", response_model=BookingStatusResponse)
def decline_reschedule_by_client(token: str, db: Session = Depends(get_db_session)) -> BookingStatusResponse:
    return bookings.client_decline_reschedule(db, token)
