"""MCP server settings, loaded from environment variables / .env."""

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    log_level: str = "INFO"

    hrms_api_url: str = "http://localhost:8001"
    hrms_api_key: SecretStr = Field(min_length=32)  # required: same key as hrms-api
    hrms_timeout_seconds: float = Field(default=10, gt=0)

    mcp_host: str = "127.0.0.1"
    mcp_port: int = Field(default=8100, gt=0, lt=65536)

    @field_validator("hrms_api_key")
    @classmethod
    def _reject_placeholder(cls, value: SecretStr) -> SecretStr:
        if value.get_secret_value().startswith("replace-me"):
            raise ValueError("HRMS_API_KEY is still the placeholder; copy it from hrms-api/.env")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
