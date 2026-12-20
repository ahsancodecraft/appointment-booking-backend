from datetime import datetime, timedelta, timezone

import pytest

from app.domain.appointment import AppointmentStatus, ProviderAvailabilityWindow, ServiceSnapshot
from app.services.booking_service import (
    BookSlotCommand,
    BookingConflictError,
    BookingForbiddenError,
    BookingService,
    InactiveServiceError,
    InvalidBookingStateError,
    OutsideAvailabilityError,
    PastBookingError,
    ServiceNotFoundError,
)
from tests.unit.fakes import InMemoryAppointmentRepository, RecordingBookingNotifier


def _build_service_with_window() -> tuple[
    BookingService, InMemoryAppointmentRepository, RecordingBookingNotifier, datetime
]:
    repo = InMemoryAppointmentRepository()
    notifier = RecordingBookingNotifier()
    base_now = datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc)  # Monday
    repo.services[1] = ServiceSnapshot(
        service_id=1,
        provider_id=10,
        duration_minutes=30,
        is_active=True,
    )
    repo.availability[(10, base_now.weekday())] = [
        ProviderAvailabilityWindow(
            provider_id=10,
            start_utc=datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc),
            end_utc=datetime(2026, 12, 21, 17, 0, tzinfo=timezone.utc),
        )
    ]
    return BookingService(repo, notifier), repo, notifier, base_now


def test_book_valid_slot_and_send_confirmation() -> None:
    service, _, notifier, now_utc = _build_service_with_window()
    start = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)

    appt = service.book_slot(
        BookSlotCommand(service_id=1, client_id=50, start_time=start),
        now_utc=now_utc,
    )

    assert appt.status == AppointmentStatus.CONFIRMED
    assert appt.slot.start == start
    assert appt.slot.end == start + timedelta(minutes=30)
    assert notifier.confirmations == [(50, appt.appointment_id)]


def test_reject_past_booking() -> None:
    service, _, _, now_utc = _build_service_with_window()
    past_start = now_utc - timedelta(minutes=5)

    with pytest.raises(PastBookingError):
        service.book_slot(
            BookSlotCommand(service_id=1, client_id=50, start_time=past_start),
            now_utc=now_utc,
        )


def test_reject_missing_and_inactive_service() -> None:
    service, repo, _, now_utc = _build_service_with_window()
    start = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)

    with pytest.raises(ServiceNotFoundError):
        service.book_slot(
            BookSlotCommand(service_id=999, client_id=50, start_time=start),
            now_utc=now_utc,
        )

    repo.services[2] = ServiceSnapshot(
        service_id=2,
        provider_id=10,
        duration_minutes=30,
        is_active=False,
    )
    with pytest.raises(InactiveServiceError):
        service.book_slot(
            BookSlotCommand(service_id=2, client_id=50, start_time=start),
            now_utc=now_utc,
        )


def test_reject_outside_availability_window() -> None:
    service, _, _, now_utc = _build_service_with_window()
    outside_start = datetime(2026, 12, 21, 16, 45, tzinfo=timezone.utc)  # ends 17:15

    with pytest.raises(OutsideAvailabilityError):
        service.book_slot(
            BookSlotCommand(service_id=1, client_id=50, start_time=outside_start),
            now_utc=now_utc,
        )


def test_overlap_conflict_and_back_to_back_allowed() -> None:
    service, _, _, now_utc = _build_service_with_window()
    first_start = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
    service.book_slot(
        BookSlotCommand(service_id=1, client_id=50, start_time=first_start),
        now_utc=now_utc,
    )

    # Overlapping slot (10:15-10:45)
    with pytest.raises(BookingConflictError):
        service.book_slot(
            BookSlotCommand(
                service_id=1,
                client_id=51,
                start_time=datetime(2026, 12, 21, 10, 15, tzinfo=timezone.utc),
            ),
            now_utc=now_utc,
        )

    # Back-to-back slot (10:30-11:00)
    second = service.book_slot(
        BookSlotCommand(
            service_id=1,
            client_id=51,
            start_time=datetime(2026, 12, 21, 10, 30, tzinfo=timezone.utc),
        ),
        now_utc=now_utc,
    )
    assert second.appointment_id is not None


def test_cancel_frees_slot_and_blocks_outsider_or_double_cancel() -> None:
    service, _, notifier, now_utc = _build_service_with_window()
    start = datetime(2026, 12, 21, 11, 0, tzinfo=timezone.utc)
    appt = service.book_slot(
        BookSlotCommand(service_id=1, client_id=50, start_time=start),
        now_utc=now_utc,
    )
    assert appt.appointment_id is not None

    with pytest.raises(BookingForbiddenError):
        service.cancel_appointment(appointment_id=appt.appointment_id, actor_id=999)

    cancelled = service.cancel_appointment(appointment_id=appt.appointment_id, actor_id=50)
    assert cancelled.status == AppointmentStatus.CANCELLED
    assert notifier.cancellations == [(50, 10, appt.appointment_id)]

    with pytest.raises(InvalidBookingStateError):
        service.cancel_appointment(appointment_id=appt.appointment_id, actor_id=50)

    # Re-booking the freed slot succeeds
    rebooked = service.book_slot(
        BookSlotCommand(service_id=1, client_id=52, start_time=start),
        now_utc=now_utc,
    )
    assert rebooked.status == AppointmentStatus.CONFIRMED
