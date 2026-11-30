"""Request/response schemas for authentication."""

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole
from app.services.auth_service import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH


class RegisterRequest(BaseModel):
    """Note: there is no `role` field. If a client sends one, Pydantic ignores
    it, so self-registered users are always employees."""

    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class LoginRequest(BaseModel):
    # Plain str (not EmailStr) to avoid an extra dependency; the value is only
    # used for a lookup, and accounts are created by admins with validation.
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    """Public view of a user. Note: no hashed_password here, ever."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds, so the client knows when to re-login
    user: UserOut
