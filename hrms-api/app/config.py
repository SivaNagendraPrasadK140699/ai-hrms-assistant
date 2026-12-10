"""Settings for the mock HRMS API, loaded from environment variables / .env."""

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Mock HRMS API"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://hrms:hrms_password@localhost:5433/hrms_core"

    # Service-to-service secret. There are no human users here: the only
    # caller is the MCP server, which proves who it is with this key.
    # REQUIRED (no default), so the API can never run unprotected by accident.
    hrms_api_key: SecretStr = Field(min_length=32)

    @field_validator("hrms_api_key")
    @classmethod
    def _reject_placeholder(cls, value: SecretStr) -> SecretStr:
        if value.get_secret_value().startswith("replace-me"):
            raise ValueError("HRMS_API_KEY is still the placeholder from .env.example")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
