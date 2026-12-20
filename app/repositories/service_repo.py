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
