from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.models import UserModel
from tests.conftest import auth_headers


def _next_tuesday_utc(hour: int = 11, minute: int = 0) -> datetime:
    now = datetime.now(timezone.utc)
    days_ahead = (1 - now.weekday()) % 7
    if days_ahead == 0 and now.hour >= 9:
        days_ahead = 7
    return (now + timedelta(days=days_ahead)).replace(
        hour=hour,
        minute=minute,
        second=0,
        microsecond=0,
    )


def test_auth_me_rejects_malformed_bearer_token(client: TestClient) -> None:
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert response.status_code == 401


def test_provider_cannot_update_another_providers_service(
    client: TestClient,
    seed_users: dict[str, tuple[UserModel, str]],
) -> None:
    _, provider_token = seed_users["provider"]
    created = client.post(
        "/api/v1/services",
        headers=auth_headers(provider_token),
        json={"title": "Provider 1 Service", "duration_minutes": 30, "price": "60.00"},
    )
    assert created.status_code == 201
    service_id = created.json()["id"]

    client.post(
        "/api/v1/auth/register",
        json={
            "email": "provider2@example.com",
            "password": "Provider2Pass123!",
            "full_name": "Dr. Two",
            "role": "PROVIDER",
        },
    )
    login2 = client.post(
        "/api/v1/auth/login",
        json={"email": "provider2@example.com", "password": "Provider2Pass123!"},
    )
    assert login2.status_code == 200
    provider2_token = login2.json()["access_token"]

    forbidden_patch = client.patch(
        f"/api/v1/services/{service_id}",
        headers=auth_headers(provider2_token),
        json={"title": "Hijacked"},
    )
    assert forbidden_patch.status_code == 403


def test_booking_nonexistent_service_returns_404(
    client: TestClient,
    seed_users: dict[str, tuple[UserModel, str]],
) -> None:
    _, client_token = seed_users["client1"]
    response = client.post(
        "/api/v1/appointments",
        headers=auth_headers(client_token),
        json={
            "service_id": 999999,
            "start_time": _next_tuesday_utc(11, 0).isoformat(),
        },
    )
    assert response.status_code == 404


def test_cancel_nonexistent_appointment_returns_404(
    client: TestClient,
    seed_users: dict[str, tuple[UserModel, str]],
) -> None:
    _, client_token = seed_users["client1"]
    response = client.patch(
        "/api/v1/appointments/999999/cancel",
        headers=auth_headers(client_token),
    )
    assert response.status_code == 404
