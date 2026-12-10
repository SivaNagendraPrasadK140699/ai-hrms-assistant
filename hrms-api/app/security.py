"""Service-to-service authentication with a shared API key.

The caller sends `X-API-Key: <secret>`. This is simpler than JWT because
there are no human users here, only one trusted caller: the MCP server.
"""

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings

# auto_error=False lets us return our own message instead of FastAPI's default.
# Declaring it this way also adds an "Authorize" button to Swagger UI (/docs).
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(
    api_key: str | None = Depends(_api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.hrms_api_key.get_secret_value()
    # compare_digest takes the same time whether the first or the last character
    # differs, so an attacker can't guess the key one character at a time.
    if api_key is None or not secrets.compare_digest(api_key.encode(), expected.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key.",
        )
