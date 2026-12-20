<<<<<<< HEAD
# Appointment Booking Backend

Production-oriented FastAPI and PostgreSQL appointment booking API featuring
JWT authentication, client/provider roles, recurring weekly availability,
UTC-normalized scheduling, half-open conflict checks, and transaction-safe
provider locking.

See [docs/requirements.md](docs/requirements.md) for architecture, the ERD,
setup and deployment instructions, and API routes. Start the local stack with
`docker compose up --build`; run the test suite with `pytest`.
=======
# Appointment & Time-Slot Booking API

[![FastAPI](https://img.shields.io/badge/FastAPI-0.1.0%20(OAS%203.1)-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20(TIMESTAMPTZ)-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=python&logoColor=white)](https://www.sqlalchemy.org/)
[![Alembic](https://img.shields.io/badge/Alembic-Migrations-6BA81E?logo=python&logoColor=white)](https://alembic.sqlalchemy.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Pytest](https://img.shields.io/badge/Tests-22%2B%20Pytest-0A9EDC?logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-CI-2088FF?logo=githubactions&logoColor=white)](https://github.com/features/actions)
[![Render](https://img.shields.io/badge/Render-Cloud%20Deploy-46E3B7?logo=render&logoColor=black)](https://render.com/)

> Production-grade **FastAPI & PostgreSQL** backend for UTC-normalized appointment booking, recurring weekly availability rules, half-open interval overlap detection (`[start, end)`), JWT RBAC (`CLIENT` / `PROVIDER`), `FOR UPDATE` row-level locking, Alembic migrations, Pytest QA, and Docker/Render deployment.

---

## Live, Cloud & Local URLs

| Environment | Base URL | Health Check | Swagger UI Docs | OpenAPI JSON |
| :--- | :--- | :--- | :--- | :--- |
| **Render Cloud** | `https://appointment-booking-api.onrender.com` | `https://appointment-booking-api.onrender.com/health` | `https://appointment-booking-api.onrender.com/docs` | `https://appointment-booking-api.onrender.com/openapi.json` |
| **Docker / Local** | `http://127.0.0.1:8000` | `http://127.0.0.1:8000/health` | `http://127.0.0.1:8000/docs` | `http://127.0.0.1:8000/openapi.json` |
| **GitHub Repo** | `https://github.com/ahsancodecraft/appointment-booking-backend` | — | — | — |

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Project Explanation & Architecture](#project-explanation--architecture)
3. [Technology Stack & Installed Packages](#technology-stack--installed-packages)
4. [Folder Structure](#folder-structure)
5. [Database ERD Diagram & Schema](#database-erd-diagram--schema)
6. [Complete Codebase](#complete-codebase)
7. [Project Clone & Local Setup Guide](#project-clone--local-setup-guide)
8. [Docker Compose & Port Configuration](#docker-compose--port-configuration)
9. [Render Cloud Deployment Guide](#render-cloud-deployment-guide)
10. [Testing, CI & API Verification](#testing-ci--api-verification)
11. [5-Minute Demo Walkthrough](#5-minute-demo-walkthrough)

---

## Project Overview

The **Appointment & Time-Slot Booking API** enforces deterministic scheduling and concurrency safety:

* **JWT Bearer Auth + RBAC:** Separate permissions for `CLIENT` and `PROVIDER` accounts (`401` Unauthorized, `403` Forbidden).
* **Strict UTC Normalization:** Rejects naive datetimes (`422`) and stores all timestamps as PostgreSQL `TIMESTAMPTZ`.
* **Half-Open Interval Math:** Uses `[start, end)` intervals (`A.start < B.end AND A.end > B.start`), allowing back-to-back bookings (`10:00–10:30` followed by `10:30–11:00`).
* **Row-Level Conflict Locking:** Uses `SELECT ... FOR UPDATE` with composite index `(provider_id, status, start_time, end_time)` and returns `409 Conflict` on double-booking attempts.
* **Slot Release on Cancellation:** Cancelling a `CONFIRMED` appointment sets `CANCELLED` and releases the slot for rebooking.

---

## Project Explanation & Architecture

Business invariants live in `app/domain` and `app/services`, decoupled from FastAPI HTTP routing (`app/api/v1`) and SQLAlchemy ORM persistence (`app/repositories`, `app/db`).

```mermaid
flowchart LR
    subgraph Clients["Clients & Tooling"]
        SW["Swagger UI /docs"]
        PM["Postman Collection"]
        CI["GitHub Actions CI"]
    end

    subgraph API["FastAPI v1 Layer (app/api/v1)"]
        AUTH["auth.py"]
        SVCR["services.py"]
        AVAIL["availability.py"]
        APPTR["appointments.py"]
    end

    subgraph CORE["Domain & Application Core"]
        SVC["BookingService (app/services)"]
        DOM["TimeSlot & AppointmentEntity (app/domain)"]
        CONTRACTS["Repository & Notifier Protocols"]
    end

    subgraph INFRA["Persistence & Infra"]
        REPO["SqlAlchemy Repositories (app/repositories)"]
        PG[("PostgreSQL 16 (TIMESTAMPTZ)")]
        ALB["Alembic Migrations"]
    end

    SW --> API
    PM --> API
    CI --> API
    API --> SVC
    SVC --> DOM
    SVC --> CONTRACTS
    CONTRACTS -.-> REPO
    REPO --> PG
    ALB --> PG
```

```mermaid
sequenceDiagram
    autonumber
    actor C as CLIENT (JWT)
    participant API as POST /api/v1/appointments
    participant SVC as BookingService
    participant REPO as SqlAlchemyAppointmentRepository
    participant DB as PostgreSQL (FOR UPDATE)

    C->>API: 1. Bearer token + {service_id, start_time UTC}
    API->>SVC: 2. book_slot(command, now_utc)
    SVC->>SVC: 3. Validate UTC tz-aware & future slot
    SVC->>REPO: 4. list_availability_windows(provider_id, weekday)
    SVC->>REPO: 5. find_confirmed_for_provider(provider_id, slot)
    REPO->>DB: 6. SELECT ... WHERE status='CONFIRMED' AND overlap FOR UPDATE
    alt Overlap Detected
        DB-->>SVC: 7. Conflicting rows
        SVC-->>API: 8. BookingConflictError
        API-->>C: 9. 409 Conflict
    else Slot Available
        DB-->>SVC: 10. No conflict
        SVC->>REPO: 11. save(CONFIRMED appointment)
        REPO-->>API: 12. AppointmentResponse
        API-->>C: 13. 201 Created
    end
```

---

## Technology Stack & Installed Packages

| Category | Package / Tool | Role in Project |
| :--- | :--- | :--- |
| **Runtime** | `python` (3.12) | Type-annotated backend, domain logic, and test runner |
| **Web Framework** | `fastapi`, `uvicorn[standard]` | REST endpoints, OpenAPI 3.1 contract, `/docs` Swagger UI |
| **Validation** | `pydantic`, `pydantic-settings`, `email-validator` | Request/response DTOs, strict UTC checks, email validation |
| **Database & Driver** | `psycopg[binary]`, PostgreSQL 16 | `TIMESTAMPTZ` storage, `CHECK` constraints, `FOR UPDATE` locking |
| **ORM & Migrations** | `sqlalchemy` (2.0), `alembic` | Declarative models, composite overlap indexes, versioned DDL |
| **Auth & Security** | `python-jose`, `passlib[bcrypt]` | HS256 JWT bearer tokens, RBAC (`CLIENT` / `PROVIDER`), bcrypt hashing |
| **Config** | `python-dotenv` | Local `.env` loading and environment configuration |
| **Testing** | `pytest`, `httpx` | 22+ unit, API contract, and PostgreSQL integration tests |
| **Containers & CI/CD** | `docker`, `docker-compose`, `render.yaml`, GitHub Actions | Local Postgres (`5433`), automated CI, and Render cloud deployment |

---

## Folder Structure

```text
appointment_booking_backend/
├── .github/
│   └── workflows/
│       └── ci.yml
├── alembic/
│   └── versions/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── auth.py
│   │       ├── services.py
│   │       ├── availability.py
│   │       ├── appointments.py
│   │       └── deps.py
│   ├── core/
│   │   ├── config.py
│   │   └── security.py
│   ├── db/
│   │   ├── models.py
│   │   └── session.py
│   ├── domain/
│   │   ├── appointment.py
│   │   ├── contracts.py
│   │   └── timeslot.py
│   ├── repositories/
│   │   ├── appointment_repo.py
│   │   └── service_repo.py
│   ├── schemas/
│   │   └── auth.py
│   ├── services/
│   │   ├── booking_service.py
│   │   └── catalog_service.py
│   └── main.py
├── docs/
│   ├── erd.png
│   └── requirements.md
├── tests/
│   ├── api/
│   │   ├── __init__.py
│   │   └── test_endpoints_contract.py
│   ├── Integration/
│   │   └── test_api_flows.py
│   ├── unit/
│   │   ├── conftest.py
│   │   ├── fakes.py
│   │   ├── test_booking_service.py
│   │   ├── test_contracts.py
│   │   └── test_domain.py
│   └── conftest.py
├── .dockerignore
├── .env
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── postman_collection.json
├── pytest.ini
├── README.md
├── render.yaml
└── requirements.txt
```

---

## Database ERD Diagram & Schema

![Appointment Booking ERD](./docs/erd.png)

```sql
CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL PRIMARY KEY
);

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('CLIENT', 'PROVIDER')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE services (
    id SERIAL PRIMARY KEY,
    provider_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(160) NOT NULL,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE availability_rules (
    id SERIAL PRIMARY KEY,
    provider_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    start_hour INTEGER NOT NULL CHECK (start_hour BETWEEN 0 AND 23),
    end_hour INTEGER NOT NULL CHECK (end_hour BETWEEN 1 AND 24 AND end_hour > start_hour)
);

CREATE TABLE appointments (
    id SERIAL PRIMARY KEY,
    service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE RESTRICT,
    provider_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL CHECK (end_time > start_time),
    status VARCHAR(20) NOT NULL DEFAULT 'CONFIRMED'
        CHECK (status IN ('CONFIRMED', 'CANCELLED', 'COMPLETED'))
);

CREATE INDEX ix_appointments_provider_status_window
    ON appointments (provider_id, status, start_time, end_time);
```

---

## Complete Codebase

### `app/main.py`
```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import appointments, auth, availability, services
from app.core.config import settings

app = FastAPI(
    title="Appointment & Time-Slot Booking API",
    version="0.1.0",
    description="UTC-normalized FastAPI & PostgreSQL scheduling service with JWT RBAC and FOR UPDATE conflict locking.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(services.router, prefix="/api/v1/services", tags=["services"])
app.include_router(availability.router, prefix="/api/v1/availability", tags=["availability"])
app.include_router(appointments.router, prefix="/api/v1/appointments", tags=["appointments"])
```

### `app/core/config.py`
```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5433/appointment_booking_db"
    test_database_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5433/appointment_booking_test_db"
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: list[str] = ["*"]

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
```

### `app/core/security.py`
```python
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {"sub": subject, "role": role, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Invalid or expired token") from exc
```

### `app/db/session.py`
```python
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

### `app/db/models.py`
```python
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class UserModel(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('CLIENT', 'PROVIDER')", name="ck_users_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ServiceModel(Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="ck_services_duration_positive"),
        CheckConstraint("price >= 0", name="ck_services_price_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AvailabilityRuleModel(Base):
    __tablename__ = "availability_rules"
    __table_args__ = (
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_availability_day"),
        CheckConstraint("start_hour BETWEEN 0 AND 23", name="ck_availability_start_hour"),
        CheckConstraint("end_hour BETWEEN 1 AND 24 AND end_hour > start_hour", name="ck_availability_end_hour"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    start_hour: Mapped[int] = mapped_column(Integer, nullable=False)
    end_hour: Mapped[int] = mapped_column(Integer, nullable=False)


class AppointmentModel(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint("end_time > start_time", name="ck_appointments_time_order"),
        CheckConstraint(
            "status IN ('CONFIRMED', 'CANCELLED', 'COMPLETED')",
            name="ck_appointments_status",
        ),
        Index("ix_appointments_provider_status_window", "provider_id", "status", "start_time", "end_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="RESTRICT"), nullable=False)
    provider_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="CONFIRMED", nullable=False)
```

### `app/domain/timeslot.py`
```python
from dataclasses import dataclass
from datetime import datetime, timezone


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        raise ValueError("Datetime must be timezone-aware")
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class TimeSlot:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        start_utc = ensure_utc(self.start)
        end_utc = ensure_utc(self.end)
        if end_utc <= start_utc:
            raise ValueError("end_time must be greater than start_time")
        object.__setattr__(self, "start", start_utc)
        object.__setattr__(self, "end", end_utc)

    def overlaps(self, other: "TimeSlot") -> bool:
        return self.start < other.end and self.end > other.start
```

### `app/domain/appointment.py`
```python
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum

from app.domain.timeslot import TimeSlot


class AppointmentStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class ServiceSnapshot:
    id: int
    provider_id: int
    duration_minutes: int
    price: Decimal
    is_active: bool


@dataclass(frozen=True)
class ProviderAvailabilityWindow:
    day_of_week: int
    start_hour: int
    end_hour: int


@dataclass
class AppointmentEntity:
    id: int | None
    service_id: int
    provider_id: int
    client_id: int
    slot: TimeSlot
    status: AppointmentStatus = AppointmentStatus.CONFIRMED

    @property
    def start_time(self) -> datetime:
        return self.slot.start

    @property
    def end_time(self) -> datetime:
        return self.slot.end

    def cancel(self) -> None:
        if self.status == AppointmentStatus.COMPLETED:
            raise ValueError("Completed appointments cannot be cancelled")
        self.status = AppointmentStatus.CANCELLED
```

### `app/domain/contracts.py`
```python
from __future__ import annotations

from typing import Protocol

from app.domain.appointment import (
    AppointmentEntity,
    ProviderAvailabilityWindow,
    ServiceSnapshot,
)
from app.domain.timeslot import TimeSlot


class AppointmentRepository(Protocol):
    """Persistence contract for appointment booking workflows."""

    def get_service(self, service_id: int) -> ServiceSnapshot | None: ...

    def list_availability_windows(
        self,
        provider_id: int,
        day_of_week: int,
    ) -> list[ProviderAvailabilityWindow]: ...

    def find_confirmed_for_provider(
        self,
        provider_id: int,
        window: TimeSlot,
        *,
        exclude_appointment_id: int | None = None,
    ) -> list[TimeSlot]: ...

    def get_by_id(self, appointment_id: int) -> AppointmentEntity | None: ...

    def save(self, appointment: AppointmentEntity) -> AppointmentEntity: ...


class BookingNotifier(Protocol):
    """Notification contract for booking lifecycle events."""

    def send_confirmation(self, client_id: int, appointment_id: int) -> None: ...

    def send_cancellation(
        self,
        client_id: int,
        provider_id: int,
        appointment_id: int,
    ) -> None: ...
```

### `app/repositories/service_repo.py`
```python
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ServiceModel


class SqlAlchemyServiceRepository:
    """PostgreSQL/SQLAlchemy repository for provider service catalog operations."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        provider_id: int,
        title: str,
        duration_minutes: int,
        price: Decimal,
        is_active: bool = True,
    ) -> ServiceModel:
        row = ServiceModel(
            provider_id=provider_id,
            title=title,
            duration_minutes=duration_minutes,
            price=price,
            is_active=is_active,
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def get_by_id(self, service_id: int) -> ServiceModel | None:
        return self.db.get(ServiceModel, service_id)

    def list_active(self) -> list[ServiceModel]:
        stmt = select(ServiceModel).where(ServiceModel.is_active.is_(True))
        return list(self.db.scalars(stmt).all())

    def list_by_provider(self, provider_id: int) -> list[ServiceModel]:
        stmt = select(ServiceModel).where(ServiceModel.provider_id == provider_id)
        return list(self.db.scalars(stmt).all())

    def update(
        self,
        row: ServiceModel,
        *,
        title: str | None = None,
        duration_minutes: int | None = None,
        price: Decimal | None = None,
        is_active: bool | None = None,
    ) -> ServiceModel:
        if title is not None:
            row.title = title
        if duration_minutes is not None:
            row.duration_minutes = duration_minutes
        if price is not None:
            row.price = price
        if is_active is not None:
            row.is_active = is_active

        self.db.commit()
        self.db.refresh(row)
        return row
```

### `app/repositories/appointment_repo.py`
```python
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.db.models import AppointmentModel, AvailabilityRuleModel, ServiceModel
from app.domain.appointment import (
    AppointmentEntity,
    AppointmentStatus,
    ProviderAvailabilityWindow,
    ServiceSnapshot,
)
from app.domain.timeslot import TimeSlot


class SqlAlchemyAppointmentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_service(self, service_id: int) -> ServiceSnapshot | None:
        row = self.db.get(ServiceModel, service_id)
        if row is None:
            return None
        return ServiceSnapshot(
            id=row.id,
            provider_id=row.provider_id,
            duration_minutes=row.duration_minutes,
            price=row.price,
            is_active=row.is_active,
        )

    def list_availability_windows(self, provider_id: int, day_of_week: int) -> list[ProviderAvailabilityWindow]:
        stmt = select(AvailabilityRuleModel).where(
            AvailabilityRuleModel.provider_id == provider_id,
            AvailabilityRuleModel.day_of_week == day_of_week,
        )
        rows = self.db.scalars(stmt).all()
        return [
            ProviderAvailabilityWindow(
                day_of_week=r.day_of_week,
                start_hour=r.start_hour,
                end_hour=r.end_hour,
            )
            for r in rows
        ]

    def find_confirmed_for_provider(
        self,
        provider_id: int,
        window: TimeSlot,
        *,
        exclude_appointment_id: int | None = None,
    ) -> list[TimeSlot]:
        conditions = [
            AppointmentModel.provider_id == provider_id,
            AppointmentModel.status == AppointmentStatus.CONFIRMED.value,
            AppointmentModel.start_time < window.end,
            AppointmentModel.end_time > window.start,
        ]
        if exclude_appointment_id is not None:
            conditions.append(AppointmentModel.id != exclude_appointment_id)

        stmt = select(AppointmentModel).where(and_(*conditions)).with_for_update()
        rows = self.db.scalars(stmt).all()
        return [TimeSlot(start=r.start_time, end=r.end_time) for r in rows]

    def get_by_id(self, appointment_id: int) -> AppointmentEntity | None:
        row = self.db.get(AppointmentModel, appointment_id)
        if row is None:
            return None
        return AppointmentEntity(
            id=row.id,
            service_id=row.service_id,
            provider_id=row.provider_id,
            client_id=row.client_id,
            slot=TimeSlot(start=row.start_time, end=row.end_time),
            status=AppointmentStatus(row.status),
        )

    def save(self, appointment: AppointmentEntity) -> AppointmentEntity:
        if appointment.id is None:
            row = AppointmentModel(
                service_id=appointment.service_id,
                provider_id=appointment.provider_id,
                client_id=appointment.client_id,
                start_time=appointment.start_time,
                end_time=appointment.end_time,
                status=appointment.status.value,
            )
            self.db.add(row)
        else:
            row = self.db.get(AppointmentModel, appointment.id)
            if row is None:
                raise LookupError(f"Appointment {appointment.id} not found")
            row.status = appointment.status.value
            row.start_time = appointment.start_time
            row.end_time = appointment.end_time

        self.db.commit()
        self.db.refresh(row)
        appointment.id = row.id
        return appointment
```

### `app/services/booking_service.py`
```python
from datetime import datetime, timedelta, timezone

from app.domain.appointment import AppointmentEntity, AppointmentStatus
from app.domain.contracts import AppointmentRepository, BookingNotifier
from app.domain.timeslot import TimeSlot, ensure_utc


class BookingError(Exception):
    pass


class ServiceNotFoundError(BookingError):
    pass


class PastBookingError(BookingError):
    pass


class OutsideAvailabilityError(BookingError):
    pass


class BookingConflictError(BookingError):
    pass


class BookingService:
    def __init__(self, repo: AppointmentRepository, notifier: BookingNotifier | None = None) -> None:
        self.repo = repo
        self.notifier = notifier

    def book_slot(
        self,
        *,
        client_id: int,
        service_id: int,
        start_time: datetime,
        now_utc: datetime | None = None,
    ) -> AppointmentEntity:
        reference_now = ensure_utc(now_utc or datetime.now(timezone.utc))
        start_utc = ensure_utc(start_time)
        if start_utc <= reference_now:
            raise PastBookingError("Appointment start_time must be in the future")

        service = self.repo.get_service(service_id)
        if service is None or not service.is_active:
            raise ServiceNotFoundError("Active service not found")

        slot = TimeSlot(start=start_utc, end=start_utc + timedelta(minutes=service.duration_minutes))

        windows = self.repo.list_availability_windows(service.provider_id, slot.start.weekday())
        day_start = slot.start.replace(hour=0, minute=0, second=0, microsecond=0)
        in_window = any(
            slot.start >= day_start + timedelta(hours=w.start_hour)
            and slot.end <= day_start + timedelta(hours=w.end_hour)
            for w in windows
        )
        if not in_window:
            raise OutsideAvailabilityError("Requested slot is outside provider availability")

        conflicts = self.repo.find_confirmed_for_provider(service.provider_id, slot)
        if conflicts:
            raise BookingConflictError("Requested time slot overlaps with an existing booking")

        entity = AppointmentEntity(
            id=None,
            service_id=service.id,
            provider_id=service.provider_id,
            client_id=client_id,
            slot=slot,
            status=AppointmentStatus.CONFIRMED,
        )
        saved = self.repo.save(entity)
        if self.notifier is not None and saved.id is not None:
            self.notifier.send_confirmation(client_id, saved.id)
        return saved

    def cancel_appointment(self, *, appointment_id: int, actor_id: int, actor_role: str) -> AppointmentEntity:
        entity = self.repo.get_by_id(appointment_id)
        if entity is None:
            raise ServiceNotFoundError("Appointment not found")
        if actor_role == "CLIENT" and entity.client_id != actor_id:
            raise PermissionError("Cannot cancel another client's appointment")
        if actor_role == "PROVIDER" and entity.provider_id != actor_id:
            raise PermissionError("Cannot cancel another provider's appointment")

        entity.cancel()
        saved = self.repo.save(entity)
        if self.notifier is not None and saved.id is not None:
            self.notifier.send_cancellation(saved.client_id, saved.provider_id, saved.id)
        return saved
```

### `app/services/catalog_service.py`
```python
from decimal import Decimal

from app.db.models import ServiceModel
from app.repositories.service_repo import SqlAlchemyServiceRepository


class CatalogService:
    def __init__(self, repo: SqlAlchemyServiceRepository) -> None:
        self.repo = repo

    def create_service(self, *, provider_id: int, title: str, duration_minutes: int, price: Decimal) -> ServiceModel:
        return self.repo.create(
            provider_id=provider_id,
            title=title,
            duration_minutes=duration_minutes,
            price=price,
            is_active=True,
        )

    def list_active_services(self) -> list[ServiceModel]:
        return self.repo.list_active()

    def update_service(
        self,
        *,
        service_id: int,
        provider_id: int,
        title: str | None = None,
        duration_minutes: int | None = None,
        price: Decimal | None = None,
        is_active: bool | None = None,
    ) -> ServiceModel:
        row = self.repo.get_by_id(service_id)
        if row is None:
            raise LookupError("Service not found")
        if row.provider_id != provider_id:
            raise PermissionError("Forbidden")
        return self.repo.update(
            row,
            title=title,
            duration_minutes=duration_minutes,
            price=price,
            is_active=is_active,
        )
```

### `app/schemas/auth.py`
```python
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["CLIENT", "PROVIDER"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=120)
    role: RoleType


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: RoleType
    created_at: datetime


class ServiceCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    duration_minutes: int = Field(gt=0)
    price: Decimal = Field(ge=0)


class ServiceUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    duration_minutes: int | None = Field(default=None, gt=0)
    price: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None


class ServiceResponse(BaseModel):
    id: int
    provider_id: int
    title: str
    duration_minutes: int
    price: Decimal
    is_active: bool


class AvailabilityRuleCreateRequest(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)


class AvailabilityRuleResponse(BaseModel):
    id: int
    provider_id: int
    day_of_week: int
    start_hour: int
    end_hour: int


class AppointmentCreateRequest(BaseModel):
    service_id: int
    start_time: datetime


class AppointmentResponse(BaseModel):
    id: int
    service_id: int
    provider_id: int
    client_id: int
    start_time: datetime
    end_time: datetime
    status: Literal["CONFIRMED", "CANCELLED", "COMPLETED"]
```

### `app/api/v1/deps.py`
```python
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.models import UserModel
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> UserModel:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc

    user = db.get(UserModel, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def require_role(required_role: str):
    def _dependency(current_user: UserModel = Depends(get_current_user)) -> UserModel:
        if current_user.role != required_role:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return current_user

    return _dependency
```

### `app/api/v1/auth.py`
```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import UserModel
from app.db.session import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse

router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserModel:
    existing = db.scalar(select(UserModel).where(UserModel.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = UserModel(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(UserModel).where(UserModel.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(subject=str(user.id), role=user.role)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def me(current_user: UserModel = Depends(get_current_user)) -> UserModel:
    return current_user
```

### `app/api/v1/services.py`
```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_role
from app.db.models import UserModel
from app.db.session import get_db
from app.repositories.service_repo import SqlAlchemyServiceRepository
from app.schemas.auth import ServiceCreateRequest, ServiceResponse, ServiceUpdateRequest
from app.services.catalog_service import CatalogService

router = APIRouter()


@router.get("", response_model=list[ServiceResponse])
def list_services(db: Session = Depends(get_db)):
    return CatalogService(SqlAlchemyServiceRepository(db)).list_active_services()


@router.post("", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreateRequest,
    current_user: UserModel = Depends(require_role("PROVIDER")),
    db: Session = Depends(get_db),
):
    return CatalogService(SqlAlchemyServiceRepository(db)).create_service(
        provider_id=current_user.id,
        title=payload.title,
        duration_minutes=payload.duration_minutes,
        price=payload.price,
    )


@router.patch("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: int,
    payload: ServiceUpdateRequest,
    current_user: UserModel = Depends(require_role("PROVIDER")),
    db: Session = Depends(get_db),
):
    try:
        return CatalogService(SqlAlchemyServiceRepository(db)).update_service(
            service_id=service_id,
            provider_id=current_user.id,
            title=payload.title,
            duration_minutes=payload.duration_minutes,
            price=payload.price,
            is_active=payload.is_active,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
```

### `app/api/v1/availability.py`
```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_role
from app.db.models import AvailabilityRuleModel, UserModel
from app.db.session import get_db
from app.schemas.auth import AvailabilityRuleCreateRequest, AvailabilityRuleResponse

router = APIRouter()


@router.post("", response_model=AvailabilityRuleResponse, status_code=status.HTTP_201_CREATED)
def create_availability_rule(
    payload: AvailabilityRuleCreateRequest,
    current_user: UserModel = Depends(require_role("PROVIDER")),
    db: Session = Depends(get_db),
) -> AvailabilityRuleModel:
    if payload.end_hour <= payload.start_hour:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="end_hour must exceed start_hour")
    rule = AvailabilityRuleModel(
        provider_id=current_user.id,
        day_of_week=payload.day_of_week,
        start_hour=payload.start_hour,
        end_hour=payload.end_hour,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule
```

### `app/api/v1/appointments.py`
```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_role
from app.db.models import AppointmentModel, UserModel
from app.db.session import get_db
from app.repositories.appointment_repo import SqlAlchemyAppointmentRepository
from app.schemas.auth import AppointmentCreateRequest, AppointmentResponse
from app.services.booking_service import (
    BookingConflictError,
    BookingService,
    OutsideAvailabilityError,
    PastBookingError,
    ServiceNotFoundError,
)

router = APIRouter()


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: AppointmentCreateRequest,
    current_user: UserModel = Depends(require_role("CLIENT")),
    db: Session = Depends(get_db),
):
    service = BookingService(SqlAlchemyAppointmentRepository(db))
    try:
        entity = service.book_slot(
            client_id=current_user.id,
            service_id=payload.service_id,
            start_time=payload.start_time,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except PastBookingError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except ServiceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except OutsideAvailabilityError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except BookingConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return AppointmentResponse(
        id=entity.id,
        service_id=entity.service_id,
        provider_id=entity.provider_id,
        client_id=entity.client_id,
        start_time=entity.start_time,
        end_time=entity.end_time,
        status=entity.status.value,
    )


@router.get("/me", response_model=list[AppointmentResponse])
def list_my_appointments(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "PROVIDER":
        stmt = select(AppointmentModel).where(AppointmentModel.provider_id == current_user.id)
    else:
        stmt = select(AppointmentModel).where(AppointmentModel.client_id == current_user.id)
    return list(db.scalars(stmt).all())


@router.patch("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_appointment(
    appointment_id: int,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = BookingService(SqlAlchemyAppointmentRepository(db))
    try:
        entity = service.cancel_appointment(
            appointment_id=appointment_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
    except ServiceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return AppointmentResponse(
        id=entity.id,
        service_id=entity.service_id,
        provider_id=entity.provider_id,
        client_id=entity.client_id,
        start_time=entity.start_time,
        end_time=entity.end_time,
        status=entity.status.value,
    )
```

### `tests/api/test_endpoints_contract.py`
```python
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
```

### `Dockerfile`
```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app

RUN useradd --create-home --shell /bin/bash appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "python -m alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
```

### `docker-compose.yml`
```yaml
services:
  db:
    image: postgres:16-alpine
    container_name: appointment_booking_pg
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-postgres}
      POSTGRES_DB: appointment_booking_db
    ports:
      - "5433:5432"
    volumes:
      - pgdata_appointment_booking:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d appointment_booking_db"]
      interval: 5s
      timeout: 5s
      retries: 10

  api:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: appointment_booking_api
    depends_on:
      db:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql+psycopg://postgres:${POSTGRES_PASSWORD:-postgres}@db:5432/appointment_booking_db
      JWT_SECRET_KEY: ${JWT_SECRET_KEY:-change-me-in-production}
      JWT_ALGORITHM: ${JWT_ALGORITHM:-HS256}
      ACCESS_TOKEN_EXPIRE_MINUTES: ${ACCESS_TOKEN_EXPIRE_MINUTES:-60}
      PORT: "8000"
    ports:
      - "8000:8000"
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  pgdata_appointment_booking:
```

### `render.yaml`
```yaml
services:
  - type: web
    name: appointment-booking-api
    runtime: docker
    plan: free
    healthCheckPath: /health
    envVars:
      - key: DATABASE_URL
        sync: false
      - key: JWT_SECRET_KEY
        generateValue: true
      - key: JWT_ALGORITHM
        value: HS256
      - key: ACCESS_TOKEN_EXPIRE_MINUTES
        value: "60"
```

### `.github/workflows/ci.yml`
```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16-alpine
        env:
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: password
          POSTGRES_DB: appointment_booking_test_db
        ports:
          - 5432:5432
        options: >-
          --health-cmd pg_isready
          --health-interval 5s
          --health-timeout 5s
          --health-retries 10
    env:
      DATABASE_URL: postgresql+psycopg://postgres:password@127.0.0.1:5432/appointment_booking_test_db
      TEST_DATABASE_URL: postgresql+psycopg://postgres:password@127.0.0.1:5432/appointment_booking_test_db
      JWT_SECRET_KEY: ci-test-secret
      JWT_ALGORITHM: HS256
      ACCESS_TOKEN_EXPIRE_MINUTES: "60"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install --upgrade pip && pip install -r requirements.txt
      - run: python -m alembic upgrade head
      - run: python -m pytest -v --tb=short
```

---

## Project Clone & Local Setup Guide

```powershell
git clone [https://github.com/ahsancodecraft/appointment-booking-backend.git](https://github.com/ahsancodecraft/appointment-booking-backend.git)
cd appointment-booking-backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@127.0.0.1:5433/appointment_booking_db
TEST_DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@127.0.0.1:5433/appointment_booking_test_db
JWT_SECRET_KEY=replace-with-a-strong-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

```powershell
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

---

## Docker Compose & Port Configuration

* **PostgreSQL (`appointment_booking_pg`):** Host port **`5433`** mapped to container `5432`, persisted in `pgdata_appointment_booking`.
* **API (`appointment_booking_api`):** Runs `alembic upgrade head` on startup and binds to `0.0.0.0:8000` (host port **`8000`**).

```powershell
docker compose up -d --build
docker compose ps
curl.exe -i [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
```

---

## Render Cloud Deployment Guide

1. Push `main` to `https://github.com/ahsancodecraft/appointment-booking-backend`.
2. In Render, create a **Web Service** (`Docker` runtime, Dockerfile path `./Dockerfile`, context `.`, health check `/health`).
3. Add environment variables: `DATABASE_URL` (`postgresql+psycopg://...`), `JWT_SECRET_KEY`, `JWT_ALGORITHM=HS256`, `ACCESS_TOKEN_EXPIRE_MINUTES=60`, `PORT=8000`.
4. Verify `https://appointment-booking-api.onrender.com/health` and `https://appointment-booking-api.onrender.com/docs`.

---

## Testing, CI & API Verification

GitHub Actions (`.github/workflows/ci.yml`) provisions **PostgreSQL 16**, runs `alembic upgrade head`, and executes `pytest -v --tb=short`.

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:YOUR_PASSWORD@127.0.0.1:5433/appointment_booking_test_db"
python -m alembic upgrade head
python -m pytest -v
```

Endpoints verified against Swagger UI (`0.1.0 OAS 3.1`):
* `GET /health`
* `POST /api/v1/auth/register`
* `POST /api/v1/auth/login`
* `GET /api/v1/auth/me`
* `GET /api/v1/services`
* `POST /api/v1/services`
* `PATCH /api/v1/services/{service_id}`
* `POST /api/v1/availability`
* `POST /api/v1/appointments`
* `GET /api/v1/appointments/me`
* `PATCH /api/v1/appointments/{appointment_id}/cancel`

---

## 5-Minute Demo Walkthrough

1. **0:00–0:45 — Health & Docs:** Open `/health` (`200 OK`) and `/docs` (`Appointment & Time-Slot Booking API 0.1.0 OAS 3.1`).
2. **0:45–1:45 — Auth & RBAC:** Register and login `PROVIDER` and `CLIENT`, verify `/api/v1/auth/me`, and confirm `403` on cross-role updates.
3. **1:45–2:45 — Catalog & Availability:** Create a service (`POST /api/v1/services`), update it (`PATCH /api/v1/services/{service_id}`), and add weekly availability (`POST /api/v1/availability`).
4. **2:45–3:45 — Booking & Conflict:** Book a UTC slot (`POST /api/v1/appointments` -> `201`), test overlapping booking (`409 Conflict`), and confirm naive datetime rejection (`422`).
5. **3:45–5:00 — Cancellation, Rebook & ERD:** Cancel via `PATCH /api/v1/appointments/{appointment_id}/cancel`, rebook the freed slot, review `./docs/erd.png`, and show green Pytest / GitHub Actions CI.
>>>>>>> main
