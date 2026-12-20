from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.models import UserModel
from app.db.session import get_db
from app.repositories.appointment_repo import SqlAlchemyAppointmentRepository
from app.schemas.auth import UserRole
from app.services.booking_service import BookingService

bearer_scheme = HTTPBearer(auto_error=False)


class NoOpBookingNotifier:
    """Default notifier until email/webhook delivery is wired."""

    def send_confirmation(self, client_id: int, appointment_id: int) -> None:
        pass

    def send_cancellation(
        self,
        client_id: int,
        provider_id: int,
        appointment_id: int,
    ) -> None:
        pass


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    full_name: str
    role: UserRole


def get_booking_service(db: Session = Depends(get_db)) -> BookingService:
    repo = SqlAlchemyAppointmentRepository(db)
    notifier = NoOpBookingNotifier()
    return BookingService(repo=repo, notifier=notifier)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(UserModel, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=UserRole(user.role),
    )


def require_provider(
    current_user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    if current_user.role != UserRole.PROVIDER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only providers are allowed to perform this action",
        )
    return current_user


def require_client(
    current_user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    if current_user.role != UserRole.CLIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only clients are allowed to perform this action",
        )
    return current_user
