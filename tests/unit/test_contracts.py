from datetime import datetime, timedelta, timezone

from app.domain.appointment import (
    AppointmentEntity,
    AppointmentRepository,
    AppointmentStatus,
    BookingNotifier,
    ProviderAvailabilityWindow,
    ServiceSnapshot,
)
from app.domain.timeslot import TimeSlot
from tests.unit.fakes import InMemoryAppointmentRepository, RecordingBookingNotifier


def test_fakes_satisfy_runtime_protocols() -> None:
    repo = InMemoryAppointmentRepository()
    notifier = RecordingBookingNotifier()
    assert isinstance(repo, AppointmentRepository)
    assert isinstance(notifier, BookingNotifier)


def test_repo_excludes_cancelled_slots_from_confirmed_overlap_query() -> None:
    start = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
    slot = TimeSlot(start, 30)
    repo = InMemoryAppointmentRepository(
        services={
            1: ServiceSnapshot(
                service_id=1,
                provider_id=2,
                duration_minutes=30,
                is_active=True,
            )
        }
    )
    appt = AppointmentEntity(
        appointment_id=None,
        service_id=1,
        provider_id=2,
        client_id=3,
        slot=slot,
        status=AppointmentStatus.CANCELLED,
    )
    repo.save(appt)

    conflicts = repo.find_confirmed_for_provider(provider_id=2, window=slot)
    assert conflicts == []


def test_notifier_records_confirmation_and_cancellation() -> None:
    notifier = RecordingBookingNotifier()
    notifier.send_confirmation(client_id=3, appointment_id=10)
    notifier.send_cancellation(client_id=3, provider_id=2, appointment_id=10)

    assert notifier.confirmations == [(3, 10)]
    assert notifier.cancellations == [(3, 2, 10)]


def test_availability_window_contract_fields() -> None:
    start = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)
    window = ProviderAvailabilityWindow(
        provider_id=2,
        start_utc=start,
        end_utc=start + timedelta(hours=8),
    )
    assert window.provider_id == 2
    assert window.end_utc > window.start_utc
