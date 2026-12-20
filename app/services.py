from datetime import UTC, date, datetime, time

from app.domain.repositories import (
    AppointmentRepository,
    AvailabilityRepository,
    UserRepository,
)
from app.models import Appointment, AppointmentStatus, AvailabilityRule, User, UserRole


class BookingError(Exception):
    pass


class ConflictError(BookingError):
    pass


class NotFoundError(BookingError):
    pass


def normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Datetime must include a timezone.")
    return value.astimezone(UTC)


class BookingService:
    def __init__(
        self,
        users: UserRepository,
        availability: AvailabilityRepository,
        appointments: AppointmentRepository,
    ):
        self.users = users
        self.availability = availability
        self.appointments = appointments

    def create_availability(
        self, provider_id: int, weekday: int, starts_at: time, ends_at: time
    ) -> AvailabilityRule:
        if self.users.get(provider_id) is None:
            raise NotFoundError("Provider not found.")
        if starts_at >= ends_at:
            raise ValueError("Availability start must be before end.")
        rule = AvailabilityRule(
            provider_id=provider_id, weekday=weekday, starts_at=starts_at, ends_at=ends_at
        )
        self.availability.add(rule)
        return rule

    def create_appointment(
        self, client_id: int, provider_id: int, starts_at: datetime, ends_at: datetime
    ) -> Appointment:
        starts_at, ends_at = normalize_utc(starts_at), normalize_utc(ends_at)
        if starts_at >= ends_at:
            raise ValueError("Appointment start must be before end.")
        if starts_at <= datetime.now(UTC):
            raise ValueError("Appointment must start in the future.")
        if starts_at.date() != ends_at.date():
            raise ValueError("Appointments must start and end on the same UTC date.")

        provider = self.users.lock(provider_id)
        if provider is None or provider.role != UserRole.PROVIDER:
            raise NotFoundError("Provider not found.")
        if self.users.get(client_id) is None:
            raise NotFoundError("Client not found.")

        rules = self.availability.for_provider(provider_id, starts_at.weekday())
        if not any(rule.starts_at <= starts_at.time() and rule.ends_at >= ends_at.time() for rule in rules):
            raise ValueError("Appointment is outside the provider's availability.")

        if self.appointments.overlapping(provider_id, starts_at, ends_at):
            raise ConflictError("The provider is already booked for this time.")

        appointment = Appointment(
            provider_id=provider_id,
            client_id=client_id,
            starts_at=starts_at,
            ends_at=ends_at,
        )
        self.appointments.add(appointment)
        return appointment

    def cancel_appointment(self, appointment_id: int, user: User) -> Appointment:
        appointment = self.appointments.lock(appointment_id)
        if appointment is None:
            raise NotFoundError("Appointment not found.")
        if user.role == UserRole.CLIENT and appointment.client_id != user.id:
            raise NotFoundError("Appointment not found.")
        if user.role == UserRole.PROVIDER and appointment.provider_id != user.id:
            raise NotFoundError("Appointment not found.")
        if appointment.status == AppointmentStatus.CANCELLED:
            raise ConflictError("Appointment is already cancelled.")
        appointment.status = AppointmentStatus.CANCELLED
        return self.appointments.update(appointment)

    def list_appointments(self, user: User, from_date: date | None = None) -> list[Appointment]:
        return self.appointments.for_user(user.id, user.role, from_date)
