"""The single place in the app that talks to the LLM.

Uses the official `openai` SDK, which works with OpenAI itself and with any
OpenAI-compatible server (Ollama locally, and many cloud providers). Which one
is used is decided entirely by LLM_BASE_URL / LLM_MODEL / LLM_API_KEY.

Everything outside this module sees only our own LLMError types, never SDK
exceptions, so the provider or SDK can change without touching other code.
"""

import logging
import time
from functools import lru_cache
from typing import Literal, TypedDict

import openai
from openai import OpenAI

from app.core.config import Settings, get_settings
from app.core.errors import AIServiceError

logger = logging.getLogger(__name__)


class ChatMessage(TypedDict):
    """One message in the format every OpenAI-compatible API expects."""

    role: Literal["system", "user", "assistant"]
    content: str


# ---- Errors ------------------------------------------------------------------
# Each error knows which HTTP status to return and a message safe to show users.
# Technical details go to the logs, not to the browser.


class LLMError(AIServiceError):
    """Base for all LLM failures (inherits status_code / user_message)."""


class LLMUnavailableError(LLMError):
    """Cannot connect, or the server returned a 5xx error."""


class LLMTimeoutError(LLMError):
    status_code = 504
    user_message = "The AI assistant took too long to respond. Please try again."


class LLMRateLimitError(LLMError):
    status_code = 429
    user_message = "The AI assistant is receiving too many requests. Please wait a moment."


class LLMConfigurationError(LLMError):
    """Our setup is wrong (bad API key, unknown model, ...). Needs a developer."""

    user_message = "The AI assistant is not configured correctly. Please contact support."


class LLMResponseError(LLMError):
    """The LLM answered, but with nothing usable."""

    status_code = 502
    user_message = "The AI assistant returned an empty response. Please try again."


# ---- Service -----------------------------------------------------------------


class LLMService:
    def __init__(self, settings: Settings, client: OpenAI | None = None) -> None:
        self.model = settings.llm_model
        self.temperature = settings.llm_temperature
        self.max_tokens = settings.llm_max_tokens
        # `client` can be injected by tests; normally we build the real one.
        self.client = client or OpenAI(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key.get_secret_value(),
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    def generate(self, messages: list[ChatMessage]) -> str:
        """Send the conversation to the LLM and return the reply text."""
        started = time.perf_counter()
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        # Order matters: APITimeoutError is a subclass of APIConnectionError,
        # so the more specific one must be caught first.
        except openai.APITimeoutError as exc:
            logger.warning("LLM timed out after %.1fs", time.perf_counter() - started)
            raise LLMTimeoutError() from exc
        except openai.APIConnectionError as exc:
            logger.error("Cannot connect to LLM server: %s", exc)
            raise LLMUnavailableError() from exc
        except openai.RateLimitError as exc:
            logger.warning("LLM rate limit hit: %s", exc)
            raise LLMRateLimitError() from exc
        except (openai.AuthenticationError, openai.PermissionDeniedError) as exc:
            logger.error("LLM rejected our credentials; check LLM_API_KEY: %s", exc)
            raise LLMConfigurationError() from exc
        except openai.NotFoundError as exc:
            logger.error(
                "LLM model %r not found (for Ollama run: ollama pull %s): %s",
                self.model,
                self.model,
                exc,
            )
            raise LLMConfigurationError() from exc
        except openai.APIStatusError as exc:
            # Any other HTTP error, e.g. 500, or Ollama's "not enough memory".
            logger.error("LLM server error %s: %s", exc.status_code, exc)
            raise LLMUnavailableError() from exc

        content = response.choices[0].message.content if response.choices else None
        if not content or not content.strip():
            logger.error("LLM returned an empty reply")
            raise LLMResponseError()

        usage = response.usage
        logger.info(
            "LLM reply from %s in %.1fs (prompt tokens: %s, reply tokens: %s)",
            self.model,
            time.perf_counter() - started,
            usage.prompt_tokens if usage else "?",
            usage.completion_tokens if usage else "?",
        )
        return content.strip()


@lru_cache
def get_llm_service() -> LLMService:
    """FastAPI dependency. One shared instance, so the HTTP connection pool
    inside the OpenAI client is reused across requests."""
    return LLMService(get_settings())
