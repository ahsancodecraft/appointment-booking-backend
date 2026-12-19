# Requirements Note — Appointment Booking System Backend

## 1. Overview
The Appointment Booking System is a FastAPI and PostgreSQL backend service designed around a hexagonal-inspired architecture (`domain`, `repositories`, `services`, `api/v1`, `db`, and `core`). It enforces deterministic scheduling, role-based access control, schema migrations via Alembic, and PostgreSQL-backed integration and unit testing.

## 2. Database Schema & ERD
![Appointment Booking ERD](./docs/erd.png)

The core relational schema is managed with SQLAlchemy 2.0 and Alembic migrations against PostgreSQL:
* **users:** Accounts with unique email, hashed password, role (`CLIENT` / `PROVIDER`), and UTC `created_at` timestamp.
* **services:** Provider-owned service offerings with duration in minutes, `NUMERIC(10,2)` price, and active status.
* **availability_rules:** Recurring weekly UTC availability windows (`day_of_week`, `start_hour`, `end_hour`) linked to a provider.
* **appointments:** Scheduled bookings linking `service_id`, `provider_id`, and `client_id` with `TIMESTAMPTZ` start/end bounds and lifecycle status (`CONFIRMED`, `CANCELLED`, `COMPLETED`).

## 3. Roles & Permissions (RBAC)
Authentication uses JWT bearer tokens containing the user identifier (`sub`) and role (`role`), validated against PostgreSQL user records.

* **CLIENT**
  * Can register, log in, and inspect their own profile via `/api/v1/auth/me`.
  * Can book appointments for active services (`POST /api/v1/appointments`).
  * Can list appointments where they are the client (`GET /api/v1/appointments/me`).
  * Can cancel only their own appointments (`PATCH /api/v1/appointments/{id}/cancel`).
  * Cannot create or mutate provider service catalogs or availability rules (`403 Forbidden`).
* **PROVIDER**
  * Can register, log in, and inspect their own profile via `/api/v1/auth/me`.
  * Can create, list, and update their own services (`POST /api/v1/services`, `PATCH /api/v1/services/{id}`).
  * Can define recurring weekly availability rules (`POST /api/v1/availability`).
  * Can view appointments associated with their provider ID (`GET /api/v1/appointments/me`).
  * Cannot modify another provider's services (`403 Forbidden`) or book slots reserved for clients (`403 Forbidden`).
* **Unauthenticated / Invalid Token**
  * Rejected with `401 Unauthorized` on protected routes.

## 4. UTC & Timezone Rules
* **Storage:** All persisted timestamps (`start_time`, `end_time`, `created_at`) use PostgreSQL `TIMESTAMPTZ` (`DateTime(timezone=True)` in SQLAlchemy 2.0).
* **Input Normalization:** API schemas and `BookingService` reject naive datetimes (missing `tzinfo` or offset) and normalize aware timestamps to UTC before validation.
* **Past Booking Guard:** Requests where `start_time <= reference_now_utc` are rejected (`PastBookingError` -> `422 Unprocessable Entity`).
* **Availability Alignment:** Provider availability rules define weekday (`0`–`6`) and UTC hour boundaries (`start_hour`, `end_hour` with `end_hour > start_hour`). When evaluating a requested slot, `BookingService` aligns recurring weekday windows to the slot's UTC date so multi-week bookings behave consistently.

## 5. Overlap & Concurrency Logic
* **Half-Open Intervals:** Every booking is modeled as a `TimeSlot` covering `[start_time, end_time)` where `end_time = start_time + duration_minutes`. Back-to-back appointments (for example, `10:00–10:30` followed by `10:30–11:00`) do **not** conflict.
* **Overlap Predicate:** Two intervals `A` and `B` overlap if and only if `A.start < B.end` and `A.end > B.start`.
* **Active Scope:** Only `CONFIRMED` appointments block new bookings. `CANCELLED` appointments release their slot for rebooking.
* **Database Locking & Indexing:** `SqlAlchemyAppointmentRepository.find_confirmed_for_provider` queries overlapping `CONFIRMED` rows with `FOR UPDATE` row-level locking inside the transaction, supported by the composite index `(provider_id, status, start_time, end_time)`. Conflicts return `409 Conflict`.

## 6. Lifecycle & Constraints
* **Appointment States:** `CONFIRMED`, `CANCELLED`, `COMPLETED` (enforced by database `CHECK` constraints and domain entity transitions).
* **Database Integrity:** Foreign keys, unique email constraints, positive service durations, non-negative prices, and `end_time > start_time` are enforced at the PostgreSQL layer in addition to service guards.
