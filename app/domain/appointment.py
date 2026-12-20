from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Protocol, runtime_checkable

from app.domain.timeslot import TimeSlot


class AppointmentStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


class AppointmentPermissionError(PermissionError):
    """Raised when an unauthorized user attempts a state transition."""


class InvalidAppointmentTransitionError(ValueError):
    """Raised when an appointment state transition violates lifecycle rules."""


@dataclass(frozen=True)
class ProviderAvailabilityWindow:
    """UTC window representing one provider working slot for a given day."""

    provider_id: int
    start_utc: datetime
    end_utc: datetime


@dataclass(frozen=True)
class ServiceSnapshot:
    """Minimal catalog contract needed by the booking domain engine."""

    service_id: int
    provider_id: int
    duration_minutes: int
    is_active: bool


@dataclass
class AppointmentEntity:
    appointment_id: int | None
    service_id: int
    provider_id: int
    client_id: int
    slot: TimeSlot
    status: AppointmentStatus = AppointmentStatus.CONFIRMED

    def cancel(self, actor_id: int) -> None:
        if actor_id not in {self.client_id, self.provider_id}:
            raise AppointmentPermissionError(
                "Only the booking client or provider can cancel this appointment"
            )
        if self.status == AppointmentStatus.COMPLETED:
            raise InvalidAppointmentTransitionError(
                "Completed appointments cannot be cancelled"
            )
        if self.status != AppointmentStatus.CONFIRMED:
            raise InvalidAppointmentTransitionError(
                f"Cannot cancel appointment in status {self.status}"
            )
        self.status = AppointmentStatus.CANCELLED

    def complete(self, actor_id: int, now_utc: datetime | None = None) -> None:
        if actor_id != self.provider_id:
            raise AppointmentPermissionError(
                "Only the service provider can complete this appointment"
            )
        if self.status != AppointmentStatus.CONFIRMED:
            raise InvalidAppointmentTransitionError(
                f"Cannot complete appointment in status {self.status}"
            )

        current_time = now_utc or datetime.now(timezone.utc)
        if current_time.tzinfo is None:
            raise ValueError("Current timestamp must be timezone-aware (UTC)")
        if current_time.astimezone(timezone.utc) < self.slot.end:
            raise InvalidAppointmentTransitionError(
                "Cannot complete appointment before end_time"
            )
        self.status = AppointmentStatus.COMPLETED


@runtime_checkable
class AppointmentRepository(Protocol):
    def get_service(self, service_id: int) -> ServiceSnapshot | None:
        """Return service metadata if it exists, otherwise None."""
        ...

    def list_availability_windows(
        self,
        provider_id: int,
        day_of_week: int,
    ) -> list[ProviderAvailabilityWindow]:
        """Return configured availability windows for provider on weekday 0..6."""
        ...

    def find_confirmed_for_provider(
        self,
        provider_id: int,
        window: TimeSlot,
        *,
        exclude_appointment_id: int | None = None,
    ) -> list[TimeSlot]:
        """Return CONFIRMED appointment intervals that may overlap window."""
        ...

    def get_by_id(self, appointment_id: int) -> AppointmentEntity | None:
        """Fetch a single appointment entity by ID."""
        ...

    def save(self, appointment: AppointmentEntity) -> AppointmentEntity:
        """Persist a new or updated appointment entity."""
        ...


@runtime_checkable
class BookingNotifier(Protocol):
    def send_confirmation(self, client_id: int, appointment_id: int) -> None:
        """Send confirmation after a booking is committed."""
        ...

    def send_cancellation(
        self,
        client_id: int,
        provider_id: int,
        appointment_id: int,
    ) -> None:
        """Notify stakeholders when an appointment is cancelled."""
        ...
