"""Application settings loaded from environment variables / the .env file.

Every configurable value lives here, so the rest of the code never reads
os.environ directly. Real environment variables take priority over .env.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator, model_validator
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

    # --- LLM (any OpenAI-compatible API) ---
    # Defaults point at a local Ollama server. For OpenAI use
    # LLM_BASE_URL=https://api.openai.com/v1 and a real LLM_API_KEY.
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "phi3"
    # SecretStr hides the value when settings are printed or logged:
    # repr() shows SecretStr('**********'). Use .get_secret_value() to read it.
    llm_api_key: SecretStr = SecretStr("ollama")  # Ollama ignores the key
    # Local models on a CPU can be slow; cloud APIs usually answer in seconds.
    llm_timeout_seconds: float = Field(default=120, gt=0)
    # Retries re-send the whole request. 0 for local models (a timeout would
    # just repeat); 2 is sensible for cloud APIs with occasional hiccups.
    llm_max_retries: int = Field(default=0, ge=0)
    llm_temperature: float = Field(default=0.3, ge=0, le=2)  # low = focused, factual
    llm_max_tokens: int = Field(default=512, gt=0)  # cap on the reply length
    # How many earlier messages to resend as "memory" (see ChatService).
    llm_max_history_messages: int = Field(default=10, ge=0)
    # ...and at most this many characters of history. Small local models have
    # small context windows; when a prompt is too long, Ollama silently drops
    # the START of it, which is where our system prompt and rules live.
    llm_max_history_chars: int = Field(default=6000, ge=0)

    # --- Embeddings (any OpenAI-compatible /v1/embeddings API) ---
    # all-minilm in Ollama = sentence-transformers/all-MiniLM-L6-v2 (384 numbers).
    # Changing the model changes the vectors: run `python -m app.scripts.rebuild_index`.
    embedding_base_url: str = "http://localhost:11434/v1"
    embedding_model: str = "all-minilm"
    embedding_api_key: SecretStr = SecretStr("ollama")
    embedding_timeout_seconds: float = Field(default=60, gt=0)
    embedding_batch_size: int = Field(default=32, gt=0)  # chunks per API call

    # --- RAG ---
    # Uploaded PDFs and the FAISS index live here (relative to backend/, git-ignored).
    data_dir: Path = Path("data")
    max_upload_size_mb: int = Field(default=10, gt=0)
    chunk_size: int = Field(default=800, ge=200)  # characters per chunk
    chunk_overlap: int = Field(default=150, ge=0)  # characters shared with the previous chunk
    rag_top_k: int = Field(default=4, gt=0)  # chunks retrieved per question
    # Cosine similarity from -1 to 1. Chunks scoring below this are treated as
    # "not relevant", so the assistant says it can't find the answer.
    rag_min_score: float = Field(default=0.25, ge=-1, le=1)

    @field_validator("jwt_secret_key")
    @classmethod
    def _reject_placeholder_secret(cls, value: str) -> str:
        if value.startswith("replace-me"):
            raise ValueError(
                "JWT_SECRET_KEY is still the placeholder from .env.example; generate a real one"
            )
        return value

    @model_validator(mode="after")
    def _check_chunk_overlap(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        return self

    @property
    def documents_dir(self) -> Path:
        return self.data_dir / "documents"

    @property
    def faiss_index_path(self) -> Path:
        return self.data_dir / "faiss.index"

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
