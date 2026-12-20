from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.v1.deps import (
    CurrentUser,
    get_booking_service,
    get_current_user,
    require_client,
)
from app.db.models import AppointmentModel
from app.db.session import get_db
from app.schemas.appointment import AppointmentCreateRequest, AppointmentResponse
from app.services.booking_service import (
    BookSlotCommand,
    BookingConflictError,
    BookingError,
    BookingForbiddenError,
    BookingNotFoundError,
    BookingService,
    InactiveServiceError,
    InvalidBookingStateError,
    OutsideAvailabilityError,
    PastBookingError,
    ServiceNotFoundError,
)

router = APIRouter(prefix="/appointments", tags=["appointments"])


def _map_booking_error(exc: BookingError) -> HTTPException:
    if isinstance(exc, PastBookingError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if isinstance(exc, (ServiceNotFoundError, BookingNotFoundError)):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, (InactiveServiceError, OutsideAvailabilityError, InvalidBookingStateError)):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, BookingForbiddenError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, BookingConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: AppointmentCreateRequest,
    current_user: CurrentUser = Depends(require_client),
    booking_service: BookingService = Depends(get_booking_service),
) -> AppointmentResponse:
    try:
        entity = booking_service.book_slot(
            BookSlotCommand(
                service_id=payload.service_id,
                client_id=current_user.id,
                start_time=payload.start_time,
            )
        )
    except BookingError as exc:
        raise _map_booking_error(exc) from exc

    assert entity.appointment_id is not None
    return AppointmentResponse(
        id=entity.appointment_id,
        service_id=entity.service_id,
        provider_id=entity.provider_id,
        client_id=entity.client_id,
        start_time=entity.slot.start,
        end_time=entity.slot.end,
        status=entity.status,
    )


@router.get("/me", response_model=list[AppointmentResponse])
def list_my_appointments(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AppointmentResponse]:
    stmt = select(AppointmentModel).where(
        or_(
            AppointmentModel.client_id == current_user.id,
            AppointmentModel.provider_id == current_user.id,
        )
    )
    rows = db.scalars(stmt).all()
    return [AppointmentResponse.model_validate(row) for row in rows]


@router.patch("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_appointment(
    appointment_id: int,
    current_user: CurrentUser = Depends(get_current_user),
    booking_service: BookingService = Depends(get_booking_service),
) -> AppointmentResponse:
    try:
        entity = booking_service.cancel_appointment(
            appointment_id=appointment_id,
            actor_id=current_user.id,
        )
    except BookingError as exc:
        raise _map_booking_error(exc) from exc

    assert entity.appointment_id is not None
    return AppointmentResponse(
        id=entity.appointment_id,
        service_id=entity.service_id,
        provider_id=entity.provider_id,
        client_id=entity.client_id,
        start_time=entity.slot.start,
        end_time=entity.slot.end,
        status=entity.status,
    )
