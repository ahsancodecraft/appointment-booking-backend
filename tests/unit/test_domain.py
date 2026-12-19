from datetime import datetime, timedelta, timezone

import pytest

from app.domain.appointment import (
    AppointmentEntity,
    AppointmentPermissionError,
    AppointmentStatus,
    InvalidAppointmentTransitionError,
)
from app.domain.timeslot import TimeSlot


def test_timeslot_rejects_naive_datetime() -> None:
    naive_start = datetime(2026, 12, 20, 10, 0)
    with pytest.raises(ValueError, match="timezone-aware"):
        TimeSlot(naive_start, duration_minutes=30)


def test_timeslot_normalizes_offset_to_utc() -> None:
    # 15:00 PKT (+05:00) == 10:00 UTC
    pk_tz = timezone(timedelta(hours=5))
    slot = TimeSlot(datetime(2026, 12, 20, 15, 0, tzinfo=pk_tz), duration_minutes=45)
    assert slot.start == datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)
    assert slot.end == datetime(2026, 12, 20, 10, 45, tzinfo=timezone.utc)


def test_back_to_back_slots_do_not_overlap() -> None:
    slot_one = TimeSlot(datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc), 30)
    slot_two = TimeSlot(datetime(2026, 12, 20, 10, 30, tzinfo=timezone.utc), 30)
    assert slot_one.overlaps_with(slot_two) is False
    assert slot_two.overlaps_with(slot_one) is False


def test_overlapping_slots_detected() -> None:
    existing = TimeSlot(datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc), 60)
    overlapping = TimeSlot(datetime(2026, 12, 20, 10, 30, tzinfo=timezone.utc), 60)
    assert existing.overlaps_with(overlapping) is True


def test_cancel_by_outsider_raises_permission_error() -> None:
    slot = TimeSlot(datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc), 30)
    appt = AppointmentEntity(1, service_id=10, provider_id=2, client_id=3, slot=slot)
    with pytest.raises(AppointmentPermissionError):
        appt.cancel(actor_id=99)
    assert appt.status == AppointmentStatus.CONFIRMED


def test_cancel_twice_raises_invalid_transition() -> None:
    slot = TimeSlot(datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc), 30)
    appt = AppointmentEntity(1, service_id=10, provider_id=2, client_id=3, slot=slot)
    appt.cancel(actor_id=3)
    with pytest.raises(InvalidAppointmentTransitionError):
        appt.cancel(actor_id=2)


def test_complete_after_end_time_by_provider() -> None:
    slot = TimeSlot(datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc), 30)
    appt = AppointmentEntity(1, service_id=10, provider_id=2, client_id=3, slot=slot)
    appt.complete(actor_id=2, now_utc=datetime(2026, 12, 20, 10, 30, tzinfo=timezone.utc))
    assert appt.status == AppointmentStatus.COMPLETED
