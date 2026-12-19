from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.appointment import (
    AppointmentEntity,
    AppointmentStatus,
    ProviderAvailabilityWindow,
    ServiceSnapshot,
)
from app.domain.timeslot import TimeSlot


@dataclass
class InMemoryAppointmentRepository:
    services: dict[int, ServiceSnapshot] = field(default_factory=dict)
    availability: dict[tuple[int, int], list[ProviderAvailabilityWindow]] = field(
        default_factory=dict
    )
    appointments: dict[int, AppointmentEntity] = field(default_factory=dict)
    _next_id: int = 1

    def get_service(self, service_id: int) -> ServiceSnapshot | None:
        return self.services.get(service_id)

    def list_availability_windows(
        self,
        provider_id: int,
        day_of_week: int,
    ) -> list[ProviderAvailabilityWindow]:
        return list(self.availability.get((provider_id, day_of_week), []))

    def find_confirmed_for_provider(
        self,
        provider_id: int,
        window: TimeSlot,
        *,
        exclude_appointment_id: int | None = None,
    ) -> list[TimeSlot]:
        slots: list[TimeSlot] = []
        for appt in self.appointments.values():
            if appt.provider_id != provider_id:
                continue
            if appt.status != AppointmentStatus.CONFIRMED:
                continue
            if exclude_appointment_id is not None and appt.appointment_id == exclude_appointment_id:
                continue
            if appt.slot.overlaps_with(window):
                slots.append(appt.slot)
        return slots

    def get_by_id(self, appointment_id: int) -> AppointmentEntity | None:
        return self.appointments.get(appointment_id)

    def save(self, appointment: AppointmentEntity) -> AppointmentEntity:
        if appointment.appointment_id is None:
            appointment.appointment_id = self._next_id
            self._next_id += 1
        self.appointments[appointment.appointment_id] = appointment
        return appointment


@dataclass
class RecordingBookingNotifier:
    confirmations: list[tuple[int, int]] = field(default_factory=list)
    cancellations: list[tuple[int, int, int]] = field(default_factory=list)

    def send_confirmation(self, client_id: int, appointment_id: int) -> None:
        self.confirmations.append((client_id, appointment_id))

    def send_cancellation(
        self,
        client_id: int,
        provider_id: int,
        appointment_id: int,
    ) -> None:
        self.cancellations.append((client_id, provider_id, appointment_id))
