import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, text

from app.core.database import SessionLocal
from app.models import Appointment, AvailabilityRule, User, UserRole
from app.repositories import SqlAppointmentRepository, SqlAvailabilityRepository, SqlUserRepository
from app.services import BookingService, ConflictError

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION_TESTS") != "1",
    reason="PostgreSQL locking test runs in CI or when explicitly enabled.",
)


def test_concurrent_bookings_for_one_provider_are_serialized():
    identifier = uuid4().hex
    with SessionLocal() as session:
        provider = User(
            email=f"provider-{identifier}@example.com",
            hashed_password="unused",
            role=UserRole.PROVIDER,
        )
        clients = [
            User(
                email=f"client-{index}-{identifier}@example.com",
                hashed_password="unused",
                role=UserRole.CLIENT,
            )
            for index in range(2)
        ]
        session.add_all([provider, *clients])
        session.flush()
        provider_id = provider.id
        client_ids = [client.id for client in clients]
        booking_date = date.today() + timedelta(days=(7 - date.today().weekday()) % 7 + 7)
        session.add(
            AvailabilityRule(
                provider_id=provider_id,
                weekday=booking_date.weekday(),
                starts_at=time(9),
                ends_at=time(17),
            )
        )
        session.commit()

    start_at = datetime.combine(booking_date, time(10), tzinfo=UTC)
    end_at = datetime.combine(booking_date, time(11), tzinfo=UTC)
    first_holds_lock = Event()
    second_started = Event()
    allow_first_commit = Event()
    second_backend_pid: list[int] = []

    def book_and_hold_lock() -> bool:
        with SessionLocal() as session:
            service = BookingService(
                users=SqlUserRepository(session),
                availability=SqlAvailabilityRepository(session),
                appointments=SqlAppointmentRepository(session),
            )
            service.create_appointment(client_ids[0], provider_id, start_at, end_at)
            first_holds_lock.set()
            if not allow_first_commit.wait(timeout=10):
                raise TimeoutError("Timed out waiting to commit the first booking.")
            session.commit()
            return True

    def attempt_second_booking() -> bool:
        with SessionLocal() as session:
            backend_pid = session.scalar(select(func.pg_backend_pid()))
            second_backend_pid.append(backend_pid)
            service = BookingService(
                users=SqlUserRepository(session),
                availability=SqlAvailabilityRepository(session),
                appointments=SqlAppointmentRepository(session),
            )
            second_started.set()
            try:
                service.create_appointment(client_ids[1], provider_id, start_at, end_at)
                session.commit()
                return True
            except ConflictError:
                session.rollback()
                return False

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(book_and_hold_lock)
            assert first_holds_lock.wait(timeout=10)
            second = executor.submit(attempt_second_booking)
            assert second_started.wait(timeout=10)

            deadline = monotonic() + 10
            blocked_on_lock = False
            while monotonic() < deadline and not second.done():
                with SessionLocal() as probe:
                    wait_event = probe.scalar(
                        text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"),
                        {"pid": second_backend_pid[0]},
                    )
                if wait_event == "Lock":
                    blocked_on_lock = True
                    break
                sleep(0.02)
            assert blocked_on_lock, "Second booking did not wait for the provider row lock."
            allow_first_commit.set()
            results = [first.result(timeout=10), second.result(timeout=10)]
        assert sorted(results) == [False, True]
    finally:
        allow_first_commit.set()
        with SessionLocal() as session:
            session.execute(delete(Appointment).where(Appointment.provider_id == provider_id))
            session.execute(delete(AvailabilityRule).where(AvailabilityRule.provider_id == provider_id))
            session.execute(delete(User).where(User.id == provider_id))
            session.execute(delete(User).where(User.id.in_(client_ids)))
            session.commit()
