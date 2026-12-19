# Appointment Booking System Requirements

## Functional scope

- Register and authenticate users using signed JWT access tokens. New registrations are
  clients; provider accounts must be provisioned by a trusted operator.
- Enforce `CLIENT` and `PROVIDER` role permissions on booking and availability
  operations.
- Allow providers to define recurring weekly availability in UTC.
- Allow clients to create, list, and cancel appointments, and providers to list
  and cancel appointments on their own schedules.
- Reject bookings outside provider availability and conflicting appointments.
  Appointment intervals are half-open (`[starts_at, ends_at)`), so adjacent
  appointments do not conflict.
- Persist all appointment timestamps as UTC `TIMESTAMPTZ` values.
- Serialize competing bookings for a provider with PostgreSQL row-level
  `SELECT ... FOR UPDATE` locking before checking conflicts and inserting.

## Architecture

`app/domain` contains repository protocols, `app/models.py` contains domain
entities and persistence mappings, `app/repositories.py` implements the
SQLAlchemy 2.0 adapters, `app/services.py` contains booking rules, and
`app/api` provides the versioned HTTP interface. Alembic owns schema changes.

## Data model

```mermaid
erDiagram
    USERS ||--o{ AVAILABILITY_RULES : defines
    USERS ||--o{ APPOINTMENTS : provides
    USERS ||--o{ APPOINTMENTS : books
    USERS {
        int id PK
        string email UK
        string hashed_password
        enum role
        timestamptz created_at
    }
    AVAILABILITY_RULES {
        int id PK
        int provider_id FK
        int weekday
        time starts_at
        time ends_at
    }
    APPOINTMENTS {
        int id PK
        int provider_id FK
        int client_id FK
        timestamptz starts_at
        timestamptz ends_at
        enum status
        timestamptz created_at
    }
```

Availability `weekday` uses Python weekday numbering from Monday (`0`) through
Sunday (`6`); recurring start and end times are UTC wall-clock times. Cross-midnight
appointments are not supported.

## Local setup

Requires Python 3.12 and Docker Compose.

```sh
cp .env.example .env
docker compose up --build
```

The API is available at `http://localhost:8000`; OpenAPI docs are at
`http://localhost:8000/docs`. PostgreSQL is exposed on host port `5433`.
`DATABASE_URL=postgresql` is a local shorthand resolved to the Compose database
in containers and to localhost port 5433 in development (port 5432 in CI). For
other environments set `DATABASE_URL` to a SQLAlchemy URL using the psycopg
driver. Set `JWT_SECRET_KEY` to a unique random value of at least 32 characters
in production. The default local Compose credentials are for development only.
Create provider accounts from a trusted operator environment with
`python -m app.cli create-provider provider@example.com`; the password is
prompted and is never passed on the command line.

## API overview

- `POST /api/v1/auth/register` and `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/providers/availability` (provider)
- `GET /api/v1/providers/{provider_id}/availability`
- `POST /api/v1/appointments` (client)
- `GET /api/v1/appointments` (authenticated owner; optional `from_date`)
- `POST /api/v1/appointments/{appointment_id}/cancel` (appointment owner)

Availability input weekday is `0` to `6` and the times are UTC `HH:MM:SS`.
Appointment inputs must be ISO 8601 datetimes with an explicit UTC offset.

## Validation and deployment

Install test dependencies with `pip install -r requirements-dev.txt`, then run
`pytest` for the unit, database-backed API integration, and contract tests.
`alembic upgrade head` migrates
PostgreSQL. GitHub Actions runs tests and migrations against PostgreSQL 16.
`docker-compose.yml` runs the API and PostgreSQL locally; `render.yaml` defines
a Render web service and managed PostgreSQL database.
