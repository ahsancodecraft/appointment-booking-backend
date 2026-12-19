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
