"""Shared pytest fixtures.

We point DATABASE_URL at a throwaway SQLite file and set a test JWT secret
BEFORE importing the app, so tests never touch your real PostgreSQL database
or your real secret.
"""

import os
import tempfile

_tmp_dir = tempfile.mkdtemp(prefix="hrms-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir}/test.db"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-that-is-at-least-32-characters-long"
# Pin these so tests do not depend on values in your local backend/.env.
os.environ["ALLOW_REGISTRATION"] = "true"
os.environ["ALLOWED_EMAIL_DOMAINS"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.base import Base  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import UserRole  # noqa: E402
from app.services.auth_service import AuthService  # noqa: E402

TEST_PASSWORD = "correct-horse-battery"


@pytest.fixture()
def db():
    """A fresh, empty database for every test.

    Unit tests build tables straight from the models (fast). The migrations
    themselves are verified separately in test_migrations.py.
    """
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    with TestClient(app) as test_client:  # `with` runs the startup (lifespan) code
        yield test_client


@pytest.fixture()
def create_user(db):
    """Factory: create_user("a@x.com") -> User."""

    def _create(email="employee@example.com", role=UserRole.EMPLOYEE, password=TEST_PASSWORD):
        return AuthService(db).create_user(
            email=email, full_name="Test User", password=password, role=role
        )

    return _create


@pytest.fixture()
def login(client):
    """Factory: login("a@x.com") -> {"Authorization": "Bearer ..."}."""

    def _login(email, password=TEST_PASSWORD):
        response = client.post("/api/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login


@pytest.fixture()
def auth_headers(create_user, login):
    """Headers for a ready-made logged-in employee."""
    user = create_user()
    return login(user.email)
