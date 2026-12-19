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
