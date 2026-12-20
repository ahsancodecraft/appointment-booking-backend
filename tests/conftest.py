<<<<<<< HEAD
from datetime import UTC, date, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import create_access_token
from app.core.database import Base, get_session
from app.main import app
from app.models import AvailabilityRule, User, UserRole


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)

    with TestingSession() as session:
        provider = User(email="provider@example.com", hashed_password="unused", role=UserRole.PROVIDER)
        client = User(email="client@example.com", hashed_password="unused", role=UserRole.CLIENT)
        other_client = User(email="other-client@example.com", hashed_password="unused", role=UserRole.CLIENT)
        session.add_all([provider, client, other_client])
        session.flush()
        provider_id, client_id, other_client_id = provider.id, client.id, other_client.id
        session.add(
            AvailabilityRule(
                provider_id=provider_id,
                weekday=next_monday().weekday(),
                starts_at=time(9),
                ends_at=time(17),
            )
        )
        session.commit()
        provider_token = create_access_token(provider)
        client_token = create_access_token(client)
        other_client_token = create_access_token(other_client)

    def override_session():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    with TestClient(app) as client_api:
        yield {
            "client": client_api,
            "provider_id": provider_id,
            "client_id": client_id,
            "other_client_id": other_client_id,
            "provider_token": provider_token,
            "client_token": client_token,
            "other_client_token": other_client_token,
            "appointment_payload": appointment_payload(provider_id),
            "session_factory": TestingSession,
        }
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def next_monday() -> date:
    today = datetime.now(UTC).date()
    return today + timedelta(days=(7 - today.weekday()) % 7 + 7)


def appointment_payload(provider_id: int, start_hour: int = 9, end_hour: int = 10):
    day = next_monday().isoformat()
    return {
        "provider_id": provider_id,
        "starts_at": f"{day}T{start_hour:02d}:00:00Z",
        "ends_at": f"{day}T{end_hour:02d}:00:00Z",
    }
=======
from __future__ import annotations

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.deps import NoOpBookingNotifier, get_booking_service
from app.core.security import create_access_token, hash_password
from app.db.models import UserModel
from app.db.session import Base, get_db
from app.main import app
from app.repositories.appointment_repo import SqlAlchemyAppointmentRepository
from app.schemas.auth import UserRole
from app.services.booking_service import BookingService


def _resolve_postgres_url() -> str:
    url = os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "PostgreSQL TEST_DATABASE_URL or DATABASE_URL must be set for Phase 7 tests."
        )
    if url.startswith("sqlite"):
        raise RuntimeError("SQLite is disabled; Phase 7 tests require PostgreSQL.")
    return url


@pytest.fixture(scope="session")
def pg_engine():
    engine = create_engine(_resolve_postgres_url(), pool_pre_ping=True)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(pg_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=pg_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        with pg_engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE appointments, availability_rules, services, users "
                    "RESTART IDENTITY CASCADE;"
                )
            )


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_booking_service() -> BookingService:
        repo = SqlAlchemyAppointmentRepository(db_session)
        return BookingService(repo=repo, notifier=NoOpBookingNotifier())

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_booking_service] = _override_booking_service

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture()
def seed_users(db_session: Session) -> dict[str, tuple[UserModel, str]]:
    provider = UserModel(
        email="provider@example.com",
        password_hash=hash_password("ProviderPass123!"),
        full_name="Dr. Provider",
        role=UserRole.PROVIDER.value,
    )
    client_one = UserModel(
        email="client1@example.com",
        password_hash=hash_password("ClientPass123!"),
        full_name="Client One",
        role=UserRole.CLIENT.value,
    )
    client_two = UserModel(
        email="client2@example.com",
        password_hash=hash_password("ClientPass123!"),
        full_name="Client Two",
        role=UserRole.CLIENT.value,
    )
    db_session.add_all([provider, client_one, client_two])
    db_session.commit()
    db_session.refresh(provider)
    db_session.refresh(client_one)
    db_session.refresh(client_two)

    return {
        "provider": (provider, create_access_token(provider.id, provider.role)),
        "client1": (client_one, create_access_token(client_one.id, client_one.role)),
        "client2": (client_two, create_access_token(client_two.id, client_two.role)),
    }


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
>>>>>>> main
