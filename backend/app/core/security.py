"""Password hashing and JWT helpers.

Pure functions with no database or HTTP code, so they are easy to unit test
and reuse (the MCP server will verify the same tokens in Phase 4).
"""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

# Argon2 with library-recommended parameters. A hash looks like
# "$argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>": the algorithm, its cost
# settings and a random salt are stored inside the hash itself.
_password_hash = PasswordHash.recommended()

# Used when a login email does not exist, so the response takes the same time
# as a wrong password. Otherwise an attacker could discover valid emails by
# measuring how fast the server answers.
_DUMMY_HASH = _password_hash.hash("dummy-password-for-timing")


class InvalidTokenError(Exception):
    """The token is missing, malformed, expired or has a bad signature."""


# ---- Passwords ---------------------------------------------------------------


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return _password_hash.verify(password, hashed_password)


def burn_password_check_time(password: str) -> None:
    """Do a throwaway verification to equalise response timing."""
    _password_hash.verify(password, _DUMMY_HASH)


# ---- JWT ---------------------------------------------------------------------


def create_access_token(user_id: uuid.UUID) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),  # "subject": who the token is about
        "iat": now,  # issued at
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> uuid.UUID:
    """Return the user id inside a valid token, or raise InvalidTokenError."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            # Pin the algorithm list: never trust the "alg" written in the token.
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat"]},
        )
        if payload.get("type") != "access":
            raise InvalidTokenError("Wrong token type")
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError) as exc:  # ValueError: "sub" is not a UUID
        raise InvalidTokenError(str(exc)) from exc
