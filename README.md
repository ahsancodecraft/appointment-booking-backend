# Appointment Booking Backend

Production-oriented FastAPI and PostgreSQL appointment booking API featuring
JWT authentication, client/provider roles, recurring weekly availability,
UTC-normalized scheduling, half-open conflict checks, and transaction-safe
provider locking.

See [docs/requirements.md](docs/requirements.md) for architecture, the ERD,
setup and deployment instructions, and API routes. Start the local stack with
`docker compose up --build`; run the test suite with `pytest`.
