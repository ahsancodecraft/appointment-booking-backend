from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.domain.appointment import (
    AppointmentEntity,
    AppointmentPermissionError,
    AppointmentStatus,
    InvalidAppointmentTransitionError,
    ProviderAvailabilityWindow,
)
from app.domain.contracts import AppointmentRepository, BookingNotifier
from app.domain.timeslot import TimeSlot


class BookingError(Exception):
    """Base error for booking application workflows."""


class ServiceNotFoundError(BookingError):
    """Raised when the requested service does not exist."""


class InactiveServiceError(BookingError):
    """Raised when the requested service is inactive."""


class PastBookingError(BookingError):
    """Raised when attempting to book a slot in the past."""


class OutsideAvailabilityError(BookingError):
    """Raised when the slot falls outside provider availability windows."""


class BookingConflictError(BookingError):
    """Raised when a confirmed appointment overlaps the requested slot."""


class BookingNotFoundError(BookingError):
    """Raised when the target appointment does not exist."""


class BookingForbiddenError(BookingError):
    """Raised when an actor lacks permission for the booking action."""


class InvalidBookingStateError(BookingError):
    """Raised when the requested state transition is invalid."""


@dataclass(frozen=True)
class BookSlotCommand:
    service_id: int
    client_id: int
    start_time: datetime


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        raise ValueError("Timestamp must be timezone-aware (UTC)")
    return dt.astimezone(timezone.utc)


def _fits_window_time_of_day(window: ProviderAvailabilityWindow, slot: TimeSlot) -> bool:
    start_utc = _ensure_utc(window.start_utc)
    end_utc = _ensure_utc(window.end_utc)

    if start_utc.date() == slot.start.date():
        return slot.fits_within(start_utc, end_utc)

    # Recurring weekday rule anchored on another UTC date: align to slot's UTC date
    start_anchor = slot.start.replace(
        hour=start_utc.hour,
        minute=start_utc.minute,
        second=start_utc.second,
        microsecond=0,
    )
    end_anchor = slot.start.replace(
        hour=end_utc.hour,
        minute=end_utc.minute,
        second=end_utc.second,
        microsecond=0,
    )
    if end_anchor <= start_anchor:
        end_anchor += timedelta(days=1)

    return slot.fits_within(start_anchor, end_anchor)


class BookingService:
    """Application service orchestrating UTC-normalized appointment workflows."""

    def __init__(
        self,
        repo: AppointmentRepository,
        notifier: BookingNotifier,
    ) -> None:
        self._repo = repo
        self._notifier = notifier

    def book_slot(
        self,
        command: BookSlotCommand,
        *,
        now_utc: datetime | None = None,
    ) -> AppointmentEntity:
        start_utc = _ensure_utc(command.start_time)
        reference_now = (
            _ensure_utc(now_utc) if now_utc is not None else datetime.now(timezone.utc)
        )

        service = self._repo.get_service(command.service_id)
        if service is None:
            raise ServiceNotFoundError(f"Service {command.service_id} not found")
        if not service.is_active:
            raise InactiveServiceError(f"Service {command.service_id} is inactive")

        slot = TimeSlot(start_utc, service.duration_minutes)

        if slot.start <= reference_now:
            raise PastBookingError("Cannot book an appointment in the past or present")

        windows = self._repo.list_availability_windows(
            provider_id=service.provider_id,
            day_of_week=slot.start.weekday(),
        )
        if not any(_fits_window_time_of_day(window, slot) for window in windows):
            raise OutsideAvailabilityError(
                "Requested UTC time interval is outside provider availability"
            )

        existing_slots = self._repo.find_confirmed_for_provider(
            provider_id=service.provider_id,
            window=slot,
        )
        if any(slot.overlaps_with(existing) for existing in existing_slots):
            raise BookingConflictError(
                "Requested time slot overlaps with an existing confirmed appointment"
            )

        entity = AppointmentEntity(
            appointment_id=None,
            service_id=service.service_id,
            provider_id=service.provider_id,
            client_id=command.client_id,
            slot=slot,
            status=AppointmentStatus.CONFIRMED,
        )
        saved = self._repo.save(entity)
        assert saved.appointment_id is not None
        self._notifier.send_confirmation(
            client_id=saved.client_id,
            appointment_id=saved.appointment_id,
        )
        return saved

    def cancel_appointment(
        self,
        appointment_id: int,
        actor_id: int,
    ) -> AppointmentEntity:
        appointment = self._repo.get_by_id(appointment_id)
        if appointment is None:
            raise BookingNotFoundError(f"Appointment {appointment_id} not found")

        try:
            appointment.cancel(actor_id=actor_id)
        except AppointmentPermissionError as exc:
            raise BookingForbiddenError(str(exc)) from exc
        except InvalidAppointmentTransitionError as exc:
            raise InvalidBookingStateError(str(exc)) from exc

        saved = self._repo.save(appointment)
        assert saved.appointment_id is not None
        self._notifier.send_cancellation(
            client_id=saved.client_id,
            provider_id=saved.provider_id,
            appointment_id=saved.appointment_id,
        )
        return saved
