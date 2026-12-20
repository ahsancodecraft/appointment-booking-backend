from datetime import UTC, date, datetime, time
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_serializer, field_validator

from app.models import Appointment, AvailabilityRule, User


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserRead(BaseModel):
    id: int
    email: EmailStr
    role: str

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_user(cls, user: User):
        return cls(id=user.id, email=user.email, role=user.role.value)


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AvailabilityCreate(BaseModel):
    weekday: int = Field(ge=0, le=6)
    starts_at: time
    ends_at: time

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_utc_time(cls, value: time) -> time:
        if value.tzinfo is not None:
            raise ValueError("Availability times must be UTC wall-clock times.")
        return value

    @field_validator("ends_at")
    @classmethod
    def require_valid_window(cls, value: time, info):
        starts_at = info.data.get("starts_at")
        if starts_at and starts_at >= value:
            raise ValueError("Availability start must be before end.")
        return value


class AvailabilityRead(BaseModel):
    id: int
    provider_id: int
    weekday: int
    starts_at: time
    ends_at: time

    model_config = ConfigDict(from_attributes=True)


class AppointmentCreate(BaseModel):
    provider_id: int = Field(gt=0)
    starts_at: datetime
    ends_at: datetime

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Datetime values must include a timezone.")
        return value.astimezone(UTC)


class AppointmentRead(BaseModel):
    id: int
    provider_id: int
    client_id: int
    starts_at: datetime
    ends_at: datetime
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("starts_at", "ends_at", "created_at")
    def serialize_as_utc(self, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class AppointmentList(BaseModel):
    items: list[AppointmentRead]


def appointment_read(appointment: Appointment) -> AppointmentRead:
    return AppointmentRead.model_validate(appointment)


def availability_read(rule: AvailabilityRule) -> AvailabilityRead:
    return AvailabilityRead.model_validate(rule)
