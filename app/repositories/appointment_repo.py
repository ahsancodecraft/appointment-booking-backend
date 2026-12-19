from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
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
    """PostgreSQL/SQLAlchemy repository with row-level lock overlap checks."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_service(self, service_id: int) -> ServiceSnapshot | None:
        row = self.db.get(ServiceModel, service_id)
        if row is None:
            return None
        return ServiceSnapshot(
            service_id=row.id,
            provider_id=row.provider_id,
            duration_minutes=row.duration_minutes,
            is_active=row.is_active,
        )

    def list_availability_windows(
        self,
        provider_id: int,
        day_of_week: int,
    ) -> list[ProviderAvailabilityWindow]:
        stmt = select(AvailabilityRuleModel).where(
            AvailabilityRuleModel.provider_id == provider_id,
            AvailabilityRuleModel.day_of_week == day_of_week,
        )
        rules = self.db.scalars(stmt).all()
        windows: list[ProviderAvailabilityWindow] = []
        for rule in rules:
            # Anchor UTC day boundary; BookingService validates against exact requested slot day
            base = datetime.now(timezone.utc).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            windows.append(
                ProviderAvailabilityWindow(
                    provider_id=provider_id,
                    start_utc=base.replace(hour=rule.start_hour),
                    end_utc=base.replace(
                        hour=(0 if rule.end_hour == 24 else rule.end_hour),
                    ),
                )
            )
        return windows

    def find_confirmed_for_provider(
        self,
        provider_id: int,
        window: TimeSlot,
        *,
        exclude_appointment_id: int | None = None,
    ) -> list[TimeSlot]:
        stmt = (
            select(AppointmentModel)
            .where(
                AppointmentModel.provider_id == provider_id,
                AppointmentModel.status == AppointmentStatus.CONFIRMED.value,
                AppointmentModel.start_time < window.end,
                AppointmentModel.end_time > window.start,
            )
            .with_for_update()
        )
        if exclude_appointment_id is not None:
            stmt = stmt.where(AppointmentModel.id != exclude_appointment_id)

        rows = self.db.scalars(stmt).all()
        slots: list[TimeSlot] = []
        for row in rows:
            minutes = int((row.end_time - row.start_time).total_seconds() // 60)
            slots.append(TimeSlot(row.start_time, minutes))
        return slots

    def get_by_id(self, appointment_id: int) -> AppointmentEntity | None:
        row = self.db.get(AppointmentModel, appointment_id)
        if row is None:
            return None
        minutes = int((row.end_time - row.start_time).total_seconds() // 60)
        return AppointmentEntity(
            appointment_id=row.id,
            service_id=row.service_id,
            provider_id=row.provider_id,
            client_id=row.client_id,
            slot=TimeSlot(row.start_time, minutes),
            status=AppointmentStatus(row.status),
        )

    def save(self, appointment: AppointmentEntity) -> AppointmentEntity:
        if appointment.appointment_id is None:
            row = AppointmentModel(
                service_id=appointment.service_id,
                provider_id=appointment.provider_id,
                client_id=appointment.client_id,
                start_time=appointment.slot.start,
                end_time=appointment.slot.end,
                status=appointment.status.value,
            )
            self.db.add(row)
            self.db.flush()
            appointment.appointment_id = row.id
        else:
            row = self.db.get(AppointmentModel, appointment.appointment_id)
            if row is not None:
                row.start_time = appointment.slot.start
                row.end_time = appointment.slot.end
                row.status = appointment.status.value
                self.db.flush()
        self.db.commit()
        return appointment
