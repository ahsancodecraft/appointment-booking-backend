from datetime import date

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import BookingServiceDep, CurrentUser, SessionDep
from app.api.schemas import AppointmentCreate, AppointmentRead, appointment_read
from app.core.transactions import commit_or_rollback
from app.models import UserRole
from app.services import (
    ConflictError,
    NotFoundError,
)

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.post("", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreate,
    session: SessionDep,
    user: CurrentUser,
    service: BookingServiceDep,
):
    if user.role != UserRole.CLIENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only clients can book appointments.")
    try:
        appointment = commit_or_rollback(
            session,
            lambda: service.create_appointment(
                user.id, payload.provider_id, payload.starts_at, payload.ends_at
            ),
        )
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)) from error
    except ConflictError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except NotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    return appointment_read(appointment)


@router.get("", response_model=list[AppointmentRead])
def list_appointments(
    session: SessionDep,
    user: CurrentUser,
    service: BookingServiceDep,
    from_date: date | None = Query(default=None),
):
    return [
        appointment_read(item)
        for item in service.list_appointments(user, from_date)
    ]


@router.post("/{appointment_id}/cancel", response_model=AppointmentRead)
def cancel_appointment(
    appointment_id: int,
    session: SessionDep,
    user: CurrentUser,
    service: BookingServiceDep,
):
    try:
        appointment = commit_or_rollback(
            session, lambda: service.cancel_appointment(appointment_id, user)
        )
    except ConflictError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    except NotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    return appointment_read(appointment)
