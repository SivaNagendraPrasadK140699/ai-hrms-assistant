import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models.user import UserRole
from app.services.auth_service import (
    AuthService,
    InvalidUserDataError,
    UserAlreadyExistsError,
)
from tests.conftest import TEST_PASSWORD


# ---- Login -------------------------------------------------------------------


def test_login_returns_token_and_user(client, create_user):
    create_user("hr@example.com", role=UserRole.HR)

    response = client.post(
        "/api/auth/login", json={"email": "hr@example.com", "password": TEST_PASSWORD}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().access_token_expire_minutes * 60
    assert body["user"]["email"] == "hr@example.com"
    assert body["user"]["role"] == "hr"
    assert "hashed_password" not in body["user"]


def test_login_email_is_case_insensitive(client, create_user):
    create_user("Ravi.Kumar@Example.com")

    response = client.post(
        "/api/auth/login", json={"email": "  RAVI.KUMAR@example.com ", "password": TEST_PASSWORD}
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    "email, password",
    [
        ("employee@example.com", "wrong-password"),  # wrong password
        ("nobody@example.com", TEST_PASSWORD),  # unknown email
    ],
)
def test_bad_credentials_get_the_same_generic_error(client, create_user, email, password):
    create_user("employee@example.com")

    response = client.post("/api/auth/login", json={"email": email, "password": password})

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_inactive_user_cannot_log_in(client, db, create_user):
    user = create_user()
    user.is_active = False
    db.commit()

    response = client.post(
        "/api/auth/login", json={"email": user.email, "password": TEST_PASSWORD}
    )
    assert response.status_code == 401


# ---- Token validation (/me) --------------------------------------------------


def test_me_returns_current_user(client, auth_headers):
    response = client.get("/api/auth/me", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["email"] == "employee@example.com"


def _token(secret=None, **overrides):
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
        **overrides,
    }
    return jwt.encode(payload, secret or settings.jwt_secret_key, algorithm="HS256")


@pytest.mark.parametrize(
    "headers",
    [
        {},  # no header at all
        {"Authorization": "Bearer not-a-jwt"},  # garbage
        {"Authorization": f"Bearer {_token(secret='x' * 40)}"},  # forged signature
    ],
    ids=["missing", "malformed", "wrong-signature"],
)
def test_invalid_tokens_are_rejected(client, headers):
    response = client.get("/api/auth/me", headers=headers)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_expired_token_is_rejected(client, create_user):
    user = create_user()
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    token = _token(sub=str(user.id), iat=past, exp=past + timedelta(minutes=1))

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_token_of_deleted_user_is_rejected(client, db, create_user):
    user = create_user()
    token = create_access_token(user.id)
    db.delete(user)
    db.commit()

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_deactivated_user_token_stops_working(client, db, create_user, login):
    user = create_user()
    headers = login(user.email)
    user.is_active = False
    db.commit()

    assert client.get("/api/auth/me", headers=headers).status_code == 401


# ---- User creation (used by the admin script) --------------------------------


def test_password_is_hashed_not_stored_in_plain_text(create_user):
    user = create_user()

    assert user.hashed_password != TEST_PASSWORD
    assert user.hashed_password.startswith("$argon2")


def test_duplicate_email_is_rejected(db, create_user):
    create_user("dup@example.com")

    with pytest.raises(UserAlreadyExistsError):
        AuthService(db).create_user("DUP@example.com", "Someone", "long-enough-pw")


@pytest.mark.parametrize(
    "email, name, password",
    [
        ("not-an-email", "Name", "long-enough-pw"),
        ("ok@example.com", "   ", "long-enough-pw"),
        ("ok@example.com", "Name", "short"),
    ],
    ids=["bad-email", "blank-name", "short-password"],
)
def test_invalid_user_data_is_rejected(db, email, name, password):
    with pytest.raises(InvalidUserDataError):
        AuthService(db).create_user(email, name, password)
