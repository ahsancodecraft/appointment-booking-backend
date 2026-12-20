from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Appointment, AppointmentStatus, AvailabilityRule, User, UserRole


class SqlUserRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.flush()
        return user

    def lock(self, user_id: int) -> User | None:
        return self.session.scalar(select(User).where(User.id == user_id).with_for_update())


class SqlAvailabilityRepository:
    def __init__(self, session: Session):
        self.session = session

    def for_provider(self, provider_id: int, weekday: int) -> list[AvailabilityRule]:
        statement = (
            select(AvailabilityRule)
            .where(AvailabilityRule.provider_id == provider_id, AvailabilityRule.weekday == weekday)
            .order_by(AvailabilityRule.starts_at)
        )
        return list(self.session.scalars(statement))

    def add(self, rule: AvailabilityRule) -> AvailabilityRule:
        self.session.add(rule)
        self.session.flush()
        return rule


class SqlAppointmentRepository:
    def __init__(self, session: Session):
        self.session = session

    def overlapping(self, provider_id: int, starts_at: datetime, ends_at: datetime) -> list[Appointment]:
        statement = (
            select(Appointment)
            .where(
                Appointment.provider_id == provider_id,
                Appointment.status == AppointmentStatus.BOOKED,
                Appointment.starts_at < ends_at,
                Appointment.ends_at > starts_at,
            )
            .with_for_update()
        )
        return list(self.session.scalars(statement))

    def add(self, appointment: Appointment) -> Appointment:
        self.session.add(appointment)
        self.session.flush()
        return appointment

    def get(self, appointment_id: int) -> Appointment | None:
        return self.session.get(Appointment, appointment_id)

    def lock(self, appointment_id: int) -> Appointment | None:
        return self.session.scalar(
            select(Appointment).where(Appointment.id == appointment_id).with_for_update()
        )

    def update(self, appointment: Appointment) -> Appointment:
        self.session.flush()
        return appointment

    def for_user(
        self, user_id: int, role: str, from_date: date | None = None
    ) -> list[Appointment]:
        owner_column = Appointment.client_id if role == UserRole.CLIENT else Appointment.provider_id
        statement = select(Appointment).where(owner_column == user_id)
        if from_date:
            statement = statement.where(
                Appointment.starts_at
                >= datetime.combine(from_date, datetime.min.time()).replace(tzinfo=UTC)
            )
        return list(self.session.scalars(statement.order_by(Appointment.starts_at)))
