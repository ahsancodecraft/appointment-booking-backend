from __future__ import annotations

from typing import Protocol

from app.domain.appointment import (
    AppointmentEntity,
    ProviderAvailabilityWindow,
    ServiceSnapshot,
)
from app.domain.timeslot import TimeSlot


class AppointmentRepository(Protocol):
    """Persistence contract for appointment booking workflows."""

    def get_service(self, service_id: int) -> ServiceSnapshot | None: ...

    def list_availability_windows(
        self,
        provider_id: int,
        day_of_week: int,
    ) -> list[ProviderAvailabilityWindow]: ...

    def find_confirmed_for_provider(
        self,
        provider_id: int,
        window: TimeSlot,
        *,
        exclude_appointment_id: int | None = None,
    ) -> list[TimeSlot]: ...

    def get_by_id(self, appointment_id: int) -> AppointmentEntity | None: ...

    def save(self, appointment: AppointmentEntity) -> AppointmentEntity: ...


class BookingNotifier(Protocol):
    """Notification contract for booking lifecycle events."""

    def send_confirmation(self, client_id: int, appointment_id: int) -> None: ...

    def send_cancellation(
        self,
        client_id: int,
        provider_id: int,
        appointment_id: int,
    ) -> None: ...
