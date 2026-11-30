"""Unit tests for LLMService with a fake OpenAI client (no network, no Ollama)."""

from types import SimpleNamespace

import httpx2
import openai
import pytest

from app.core.config import get_settings
from app.llm.llm_service import (
    LLMConfigurationError,
    LLMRateLimitError,
    LLMResponseError,
    LLMService,
    LLMTimeoutError,
    LLMUnavailableError,
)

MESSAGES = [{"role": "user", "content": "Hi"}]
_REQUEST = httpx2.Request("POST", "http://llm.test/v1/chat/completions")


def _status_error(cls, status_code):
    response = httpx2.Response(status_code, request=_REQUEST)
    return cls("error from server", response=response, body=None)


def _completion(content):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
    )


class FakeClient:
    """Mimics `client.chat.completions.create(...)`."""

    def __init__(self, result=None, error=None):
        self.result, self.error, self.kwargs = result, error, None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result


def make_service(**client_args):
    client = FakeClient(**client_args)
    return LLMService(get_settings(), client=client), client


def test_returns_stripped_reply_and_sends_settings():
    service, client = make_service(result=_completion("  Hello there!  \n"))

    assert service.generate(MESSAGES) == "Hello there!"
    settings = get_settings()
    assert client.kwargs["model"] == settings.llm_model
    assert client.kwargs["messages"] == MESSAGES
    assert client.kwargs["max_tokens"] == settings.llm_max_tokens


@pytest.mark.parametrize(
    "sdk_error, expected, status",
    [
        (openai.APITimeoutError(request=_REQUEST), LLMTimeoutError, 504),
        (openai.APIConnectionError(request=_REQUEST), LLMUnavailableError, 503),
        (_status_error(openai.RateLimitError, 429), LLMRateLimitError, 429),
        (_status_error(openai.AuthenticationError, 401), LLMConfigurationError, 503),
        (_status_error(openai.NotFoundError, 404), LLMConfigurationError, 503),
        (_status_error(openai.InternalServerError, 500), LLMUnavailableError, 503),
    ],
    ids=["timeout", "connection", "rate-limit", "bad-key", "unknown-model", "server-error"],
)
def test_sdk_errors_become_our_errors(sdk_error, expected, status):
    service, _ = make_service(error=sdk_error)

    with pytest.raises(expected) as excinfo:
        service.generate(MESSAGES)
    assert excinfo.value.status_code == status


@pytest.mark.parametrize("content", [None, "", "   \n"])
def test_empty_reply_is_an_error(content):
    service, _ = make_service(result=_completion(content))

    with pytest.raises(LLMResponseError):
        service.generate(MESSAGES)


def test_api_key_is_hidden_when_settings_are_printed():
    assert get_settings().llm_api_key.get_secret_value() not in repr(get_settings())
