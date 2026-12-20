from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.domain.appointment import AppointmentStatus

UtcDatetime = Annotated[
    AwareDatetime,
    AfterValidator(lambda value: value.astimezone(timezone.utc)),
    Field(description="ISO-8601 UTC timestamp, e.g. 2026-12-22T10:00:00Z"),
]


class AvailabilityRuleCreateRequest(BaseModel):
    day_of_week: int = Field(ge=0, le=6, description="0=Monday .. 6=Sunday (UTC)")
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)

    @model_validator(mode="after")
    def validate_hours(self) -> AvailabilityRuleCreateRequest:
        if self.end_hour <= self.start_hour:
            raise ValueError("end_hour must be greater than start_hour")
        return self


class AvailabilityRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_id: int
    day_of_week: int
    start_hour: int
    end_hour: int


class AppointmentCreateRequest(BaseModel):
    service_id: int = Field(gt=0)
    start_time: UtcDatetime


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    provider_id: int
    client_id: int
    start_time: datetime
    end_time: datetime
    status: AppointmentStatus
