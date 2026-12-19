from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentUser, require_provider
from app.db.models import ServiceModel
from app.db.session import get_db
from app.schemas.service import ServiceCreateRequest, ServiceResponse, ServiceUpdateRequest

router = APIRouter(prefix="/services", tags=["services"])


@router.post("", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreateRequest,
    current_user: CurrentUser = Depends(require_provider),
    db: Session = Depends(get_db),
) -> ServiceResponse:
    row = ServiceModel(
        provider_id=current_user.id,
        title=payload.title,
        duration_minutes=payload.duration_minutes,
        price=payload.price,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ServiceResponse.model_validate(row)


@router.get("", response_model=list[ServiceResponse])
def list_services(db: Session = Depends(get_db)) -> list[ServiceResponse]:
    rows = db.scalars(select(ServiceModel).where(ServiceModel.is_active.is_(True))).all()
    return [ServiceResponse.model_validate(row) for row in rows]


@router.patch("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: int,
    payload: ServiceUpdateRequest,
    current_user: CurrentUser = Depends(require_provider),
    db: Session = Depends(get_db),
) -> ServiceResponse:
    row = db.get(ServiceModel, service_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    if row.provider_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not service owner")

    if payload.title is not None:
        row.title = payload.title
    if payload.duration_minutes is not None:
        row.duration_minutes = payload.duration_minutes
    if payload.price is not None:
        row.price = payload.price
    if payload.is_active is not None:
        row.is_active = payload.is_active

    db.commit()
    db.refresh(row)
    return ServiceResponse.model_validate(row)
