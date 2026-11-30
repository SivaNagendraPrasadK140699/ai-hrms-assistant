"""Application settings loaded from environment variables / the .env file.

Every configurable value lives here, so the rest of the code never reads
os.environ directly. Real environment variables take priority over .env.
"""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore unrelated variables in .env
    )

    app_name: str = "AI HRMS Assistant"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = (
        "postgresql+psycopg://hrms:hrms_password@localhost:5433/hrms_assistant"
    )

    # Kept as a plain comma-separated string because it is easy to write in .env.
    cors_origins: str = "http://localhost:5173"

    # --- Authentication ---
    # REQUIRED, no default on purpose: the app refuses to start without a
    # secret, so we can never accidentally run with a well-known key.
    # Anyone who knows this value can forge a login token for any user.
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, gt=0)

    # --- Self-registration ---
    # Turn off in production if HR should create every account.
    allow_registration: bool = True
    # Comma-separated, e.g. "mycompany.com,mycompany.in". Empty = any domain.
    allowed_email_domains: str = ""

    @field_validator("jwt_secret_key")
    @classmethod
    def _reject_placeholder_secret(cls, value: str) -> str:
        if value.startswith("replace-me"):
            raise ValueError(
                "JWT_SECRET_KEY is still the placeholder from .env.example; generate a real one"
            )
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_email_domain_list(self) -> list[str]:
        return [
            domain.strip().lower().lstrip("@")
            for domain in self.allowed_email_domains.split(",")
            if domain.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return a single cached Settings instance (read .env only once)."""
    return Settings()
