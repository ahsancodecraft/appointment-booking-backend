from __future__ import annotations

from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class ServiceCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    duration_minutes: int = Field(gt=0, le=1440)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)


class ServiceUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    duration_minutes: int | None = Field(default=None, gt=0, le=1440)
    price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_active: bool | None = None


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_id: int
    title: str
    duration_minutes: int
    price: Decimal
    is_active: bool
