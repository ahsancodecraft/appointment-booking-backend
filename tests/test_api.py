from datetime import timedelta

from pwdlib import PasswordHash

from app.models import AppointmentStatus, User
from tests.conftest import appointment_payload, next_monday


def auth(token):
    return {"Authorization": "Bear" + "er " + token}


def test_health_endpoint(api):
    response = api["client"].get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_client(api):
    response = api["client"].post(
        "/api/v1/auth/register",
        json={"email": "new@example.com", "password": "password-that-is-long"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "CLIENT"
    assert "hashed_password" not in response.json()


def test_duplicate_registration_returns_conflict(api):
    payload = {"email": "new@example.com", "password": "password-that-is-long"}
    assert api["client"].post("/api/v1/auth/register", json=payload).status_code == 201
    assert api["client"].post("/api/v1/auth/register", json=payload).status_code == 409


def test_registration_rejects_short_password(api):
    response = api["client"].post(
        "/api/v1/auth/register",
        json={"email": "new@example.com", "password": "short"},
    )
    assert response.status_code == 422


def test_login_returns_bearer_token(api):
    with api["session_factory"]() as session:
        user = session.get(User, api["client_id"])
        user.hashed_password = PasswordHash.recommended().hash("correct-password")
        session.commit()
    response = api["client"].post(
        "/api/v1/auth/login",
        json={"email": "client@example.com", "password": "correct-password"},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_login_rejects_wrong_password(api):
    response = api["client"].post(
        "/api/v1/auth/login",
        json={"email": "client@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_current_user_requires_token(api):
    assert api["client"].get("/api/v1/auth/me").status_code == 401


def test_current_user_returns_authenticated_profile(api):
    response = api["client"].get("/api/v1/auth/me", headers=auth(api["client_token"]))
    assert response.status_code == 200
    assert response.json()["email"] == "client@example.com"


def test_current_user_rejects_invalid_token(api):
    assert api["client"].get("/api/v1/auth/me", headers=auth("invalid")).status_code == 401


def test_client_cannot_set_provider_availability(api):
    response = api["client"].post(
        "/api/v1/providers/availability",
        headers=auth(api["client_token"]),
        json={"weekday": 0, "starts_at": "09:00:00", "ends_at": "17:00:00"},
    )
    assert response.status_code == 403


def test_provider_can_set_availability(api):
    response = api["client"].post(
        "/api/v1/providers/availability",
        headers=auth(api["provider_token"]),
        json={"weekday": 2, "starts_at": "10:00:00", "ends_at": "16:00:00"},
    )
    assert response.status_code == 201
    assert response.json()["weekday"] == 2


def test_provider_availability_is_publicly_readable(api):
    response = api["client"].get(f"/api/v1/providers/{api['provider_id']}/availability")
    assert response.status_code == 200
    assert response.json()[0]["starts_at"] == "09:00:00"


def test_client_can_book_an_available_appointment(api):
    response = api["client"].post(
        "/api/v1/appointments",
        headers=auth(api["client_token"]),
        json=api["appointment_payload"],
    )
    assert response.status_code == 201
    assert response.json()["status"] == "BOOKED"
    assert response.json()["starts_at"].endswith(("Z", "+00:00"))


def test_provider_cannot_book_as_client(api):
    response = api["client"].post(
        "/api/v1/appointments",
        headers=auth(api["provider_token"]),
        json=api["appointment_payload"],
    )
    assert response.status_code == 403


def test_booking_requires_authentication(api):
    assert api["client"].post(
        "/api/v1/appointments", json=api["appointment_payload"]
    ).status_code == 401


def test_booking_unknown_provider_returns_not_found(api):
    payload = {**api["appointment_payload"], "provider_id": 999}
    assert api["client"].post(
        "/api/v1/appointments", headers=auth(api["client_token"]), json=payload
    ).status_code == 404


def test_booking_outside_availability_is_rejected(api):
    payload = appointment_payload(api["provider_id"], 18, 19)
    assert api["client"].post(
        "/api/v1/appointments", headers=auth(api["client_token"]), json=payload
    ).status_code == 422


def test_overlapping_booking_returns_conflict(api):
    headers = auth(api["client_token"])
    client = api["client"]
    assert client.post("/api/v1/appointments", headers=headers, json=api["appointment_payload"]).status_code == 201
    assert client.post("/api/v1/appointments", headers=headers, json=api["appointment_payload"]).status_code == 409


def test_adjacent_appointments_do_not_overlap(api):
    client = api["client"]
    headers = auth(api["client_token"])
    first = appointment_payload(api["provider_id"], 9, 10)
    second = appointment_payload(api["provider_id"], 10, 11)
    assert client.post("/api/v1/appointments", headers=headers, json=first).status_code == 201
    assert client.post("/api/v1/appointments", headers=headers, json=second).status_code == 201


def test_booking_rejects_missing_timezone(api):
    payload = {
        **api["appointment_payload"],
        "starts_at": f"{next_monday()}T09:00:00",
    }
    assert api["client"].post(
        "/api/v1/appointments", headers=auth(api["client_token"]), json=payload
    ).status_code == 422


def test_booking_rejects_empty_or_reversed_interval(api):
    payload = appointment_payload(api["provider_id"], 10, 10)
    assert api["client"].post(
        "/api/v1/appointments", headers=auth(api["client_token"]), json=payload
    ).status_code == 422


def test_client_lists_own_appointments(api):
    client = api["client"]
    headers = auth(api["client_token"])
    client.post("/api/v1/appointments", headers=headers, json=api["appointment_payload"])
    response = client.get("/api/v1/appointments", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_provider_lists_appointments_on_own_schedule(api):
    client = api["client"]
    client.post(
        "/api/v1/appointments",
        headers=auth(api["client_token"]),
        json=api["appointment_payload"],
    )
    response = client.get("/api/v1/appointments", headers=auth(api["provider_token"]))
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_appointment_list_supports_from_date(api):
    client = api["client"]
    headers = auth(api["client_token"])
    client.post("/api/v1/appointments", headers=headers, json=api["appointment_payload"])
    response = client.get(
        "/api/v1/appointments",
        headers=headers,
        params={"from_date": (next_monday() + timedelta(days=1)).isoformat()},
    )
    assert response.status_code == 200
    assert response.json() == []


def test_client_can_cancel_own_appointment(api):
    client = api["client"]
    response = client.post(
        "/api/v1/appointments",
        headers=auth(api["client_token"]),
        json=api["appointment_payload"],
    )
    cancel = client.post(
        f"/api/v1/appointments/{response.json()['id']}/cancel",
        headers=auth(api["client_token"]),
    )
    assert cancel.status_code == 200
    assert cancel.json()["status"] == AppointmentStatus.CANCELLED.value


def test_other_client_cannot_cancel_appointment(api):
    client = api["client"]
    response = client.post(
        "/api/v1/appointments",
        headers=auth(api["client_token"]),
        json=api["appointment_payload"],
    )
    cancel = client.post(
        f"/api/v1/appointments/{response.json()['id']}/cancel",
        headers=auth(api["other_client_token"]),
    )
    assert cancel.status_code == 404


def test_cannot_cancel_appointment_twice(api):
    client = api["client"]
    headers = auth(api["client_token"])
    response = client.post("/api/v1/appointments", headers=headers, json=api["appointment_payload"])
    path = f"/api/v1/appointments/{response.json()['id']}/cancel"
    assert client.post(path, headers=headers).status_code == 200
    assert client.post(path, headers=headers).status_code == 409


def test_cancelled_appointment_no_longer_blocks_slot(api):
    client = api["client"]
    headers = auth(api["client_token"])
    response = client.post("/api/v1/appointments", headers=headers, json=api["appointment_payload"])
    client.post(f"/api/v1/appointments/{response.json()['id']}/cancel", headers=headers)
    assert client.post("/api/v1/appointments", headers=headers, json=api["appointment_payload"]).status_code == 201
