"""Application settings loaded from environment variables / the .env file.

Every configurable value lives here, so the rest of the code never reads
os.environ directly. Real environment variables take priority over .env.
"""

from functools import lru_cache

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

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a single cached Settings instance (read .env only once)."""
    return Settings()
