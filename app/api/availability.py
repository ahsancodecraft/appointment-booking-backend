from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import BookingServiceDep, CurrentUser, SessionDep
from app.api.schemas import AvailabilityCreate, AvailabilityRead
from app.core.transactions import commit_or_rollback
from app.models import UserRole
from app.repositories import SqlAvailabilityRepository
from app.services import BookingError, NotFoundError

router = APIRouter(prefix="/providers", tags=["availability"])


@router.post("/availability", response_model=AvailabilityRead, status_code=status.HTTP_201_CREATED)
def add_availability(
    payload: AvailabilityCreate,
    session: SessionDep,
    user: CurrentUser,
    service: BookingServiceDep,
):
    if user.role != UserRole.PROVIDER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only providers can set availability.")
    try:
        rule = commit_or_rollback(
            session,
            lambda: service.create_availability(
                user.id, payload.weekday, payload.starts_at, payload.ends_at
            ),
        )
    except NotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except BookingError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    return rule


@router.get("/{provider_id}/availability", response_model=list[AvailabilityRead])
def list_availability(provider_id: int, session: SessionDep):
    return [
        AvailabilityRead.model_validate(rule)
        for weekday in range(7)
        for rule in SqlAvailabilityRepository(session).for_provider(provider_id, weekday)
    ]
