<<<<<<< HEAD
from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql"
    jwt_secret_key: SecretStr = SecretStr("development-only-change-me-32-characters")
    jwt_access_token_minutes: int = 30
    environment: str = "development"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="after")
    def production_secret_is_strong(self):
        if self.environment == "production" and len(self.jwt_secret_key.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET_KEY must contain at least 32 characters in production.")
        if self.jwt_access_token_minutes < 1:
            raise ValueError("JWT_ACCESS_TOKEN_MINUTES must be positive.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
=======
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60


def get_settings() -> Settings:
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:admin123@127.0.0.1:5433/appointment_booking_db",
    )
    return Settings(
        database_url=database_url,
        jwt_secret_key=os.getenv("JWT_SECRET_KEY", "pZtVCZk4P2wTLlmvTZdz4dPt4C0bdwe-7IHnW_dZGk55i2jLViC-MHU9_1YRGBNtBCbz9r15LV5S_pIAJUs3Lg"),
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        access_token_expire_minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")),
    )


settings = get_settings()
>>>>>>> main
