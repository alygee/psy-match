from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admin_notification import AdminNotification
from app.models.booking_request import BookingRequest, BookingStatus
from app.models.psychologist_profile import PsychologistProfile
from app.models.slot import Slot
from app.schemas.booking import AdminBookingResponse
from app.services.booking_actions import booking_slot, opt_utc
from app.services.profiles import as_utc


def list_requests(db: Session, status: BookingStatus | None = None) -> list[AdminBookingResponse]:
    query = (
        select(BookingRequest, Slot, PsychologistProfile)
        .join(Slot, Slot.id == BookingRequest.slot_id)
        .join(PsychologistProfile, PsychologistProfile.user_id == BookingRequest.psychologist_id)
        .order_by(BookingRequest.created_at.desc(), BookingRequest.id.desc())
    )
    if status is not None:
        query = query.where(BookingRequest.status == status)
    rows = db.execute(query).all()
    failed = set(
        db.scalars(
            select(AdminNotification.request_id).where(
                AdminNotification.sent_at.is_(None), AdminNotification.last_error.is_not(None)
            )
        )
    )
    result = []
    for request, slot, profile in rows:
        pending = db.get(Slot, request.pending_slot_id) if request.pending_slot_id else None
        result.append(
            AdminBookingResponse(
                id=request.id,
                status=request.status.value,
                client_name=request.client_name,
                contact_type=request.contact_type.value,
                contact_value=request.contact_value,
                psychologist_name=profile.display_name,
                format=request.format,
                slot=booking_slot(slot),
                pending_slot=booking_slot(pending),
                reschedule_initiator=request.reschedule_initiator.value if request.reschedule_initiator else None,
                psychologist_deadline_at=opt_utc(request.psychologist_deadline_at),
                client_deadline_at=opt_utc(request.client_deadline_at),
                reschedule_deadline_at=opt_utc(request.reschedule_deadline_at),
                created_at=as_utc(request.created_at),
                notification_failed=request.id in failed,
            )
        )
    return result
