from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.models import UserModel
from tests.conftest import auth_headers


def _next_monday_utc(hour: int = 10, minute: int = 0) -> datetime:
    now = datetime.now(timezone.utc)
    days_ahead = (0 - now.weekday()) % 7
    if days_ahead == 0 and now.hour >= 9:
        days_ahead = 7
    return (now + timedelta(days=days_ahead)).replace(
        hour=hour,
        minute=minute,
        second=0,
        microsecond=0,
    )


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_duplicate_and_login_flow(client: TestClient) -> None:
    payload = {
        "email": "newprovider@example.com",
        "password": "StrongPassword123!",
        "full_name": "New Provider",
        "role": "PROVIDER",
    }
    r1 = client.post("/api/v1/auth/register", json=payload)
    assert r1.status_code == 201
    assert r1.json()["email"] == "newprovider@example.com"

    r_dup = client.post("/api/v1/auth/register", json=payload)
    assert r_dup.status_code == 409

    r_login = client.post(
        "/api/v1/auth/login",
        json={"email": "newprovider@example.com", "password": "StrongPassword123!"},
    )
    assert r_login.status_code == 200
    token = r_login.json()["access_token"]

    r_me = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert r_me.status_code == 200
    assert r_me.json()["role"] == "PROVIDER"


def test_login_invalid_credentials_and_missing_token(client: TestClient) -> None:
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401


def test_rbac_guards_for_services_and_booking(
    client: TestClient,
    seed_users: dict[str, tuple[UserModel, str]],
) -> None:
    _, provider_token = seed_users["provider"]
    _, client_token = seed_users["client1"]

    r_forbidden = client.post(
        "/api/v1/services",
        headers=auth_headers(client_token),
        json={"title": "Consult", "duration_minutes": 30, "price": "50.00"},
    )
    assert r_forbidden.status_code == 403

    r_svc = client.post(
        "/api/v1/services",
        headers=auth_headers(provider_token),
        json={"title": "Consult", "duration_minutes": 30, "price": "50.00"},
    )
    assert r_svc.status_code == 201
    service_id = r_svc.json()["id"]

    start_iso = _next_monday_utc(10, 0).isoformat()
    r_book_forbidden = client.post(
        "/api/v1/appointments",
        headers=auth_headers(provider_token),
        json={"service_id": service_id, "start_time": start_iso},
    )
    assert r_book_forbidden.status_code == 403


def test_service_update_ownership_and_inactive_toggle(
    client: TestClient,
    seed_users: dict[str, tuple[UserModel, str]],
) -> None:
    _, provider_token = seed_users["provider"]
    created = client.post(
        "/api/v1/services",
        headers=auth_headers(provider_token),
        json={"title": "Initial", "duration_minutes": 45, "price": "75.00"},
    )
    service_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/services/{service_id}",
        headers=auth_headers(provider_token),
        json={"title": "Updated", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False

    listed = client.get("/api/v1/services")
    assert listed.status_code == 200
    assert all(item["id"] != service_id for item in listed.json())


def test_booking_conflict_naive_datetime_and_cancellation_flow(
    client: TestClient,
    seed_users: dict[str, tuple[UserModel, str]],
) -> None:
    _, provider_token = seed_users["provider"]
    client1, client1_token = seed_users["client1"]
    _, client2_token = seed_users["client2"]

    svc = client.post(
        "/api/v1/services",
        headers=auth_headers(provider_token),
        json={"title": "Session", "duration_minutes": 30, "price": "100.00"},
    ).json()

    rule = client.post(
        "/api/v1/availability",
        headers=auth_headers(provider_token),
        json={"day_of_week": 0, "start_hour": 0, "end_hour": 23},
    )
    assert rule.status_code == 201

    slot_start = _next_monday_utc(10, 0)
    naive_res = client.post(
        "/api/v1/appointments",
        headers=auth_headers(client1_token),
        json={"service_id": svc["id"], "start_time": "2026-12-28T10:00:00"},
    )
    assert naive_res.status_code == 422

    b1 = client.post(
        "/api/v1/appointments",
        headers=auth_headers(client1_token),
        json={"service_id": svc["id"], "start_time": slot_start.isoformat()},
    )
    assert b1.status_code == 201
    appt_id = b1.json()["id"]

    overlap_start = slot_start + timedelta(minutes=15)
    b_conflict = client.post(
        "/api/v1/appointments",
        headers=auth_headers(client2_token),
        json={"service_id": svc["id"], "start_time": overlap_start.isoformat()},
    )
    assert b_conflict.status_code == 409

    outsider_cancel = client.patch(
        f"/api/v1/appointments/{appt_id}/cancel",
        headers=auth_headers(client2_token),
    )
    assert outsider_cancel.status_code == 403

    cancel_ok = client.patch(
        f"/api/v1/appointments/{appt_id}/cancel",
        headers=auth_headers(client1_token),
    )
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["status"] == "CANCELLED"

    b_rebook = client.post(
        "/api/v1/appointments",
        headers=auth_headers(client2_token),
        json={"service_id": svc["id"], "start_time": slot_start.isoformat()},
    )
    assert b_rebook.status_code == 201
    assert b_rebook.json()["client_id"] != client1.id

    mine = client.get("/api/v1/appointments/me", headers=auth_headers(client2_token))
    assert mine.status_code == 200
    assert len(mine.json()) == 1
