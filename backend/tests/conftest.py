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
os.environ["LLM_MODEL"] = "test-model"
os.environ["LLM_API_KEY"] = "test-llm-key-must-stay-hidden"
os.environ["LLM_MAX_HISTORY_MESSAGES"] = "10"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.base import Base  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.llm.llm_service import get_llm_service  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import UserRole  # noqa: E402
from app.services.auth_service import AuthService  # noqa: E402

TEST_PASSWORD = "correct-horse-battery"


class FakeLLM:
    """Stands in for LLMService: instant, free, and records what it was sent.

    Set `fake_llm.error = SomeLLMError()` in a test to simulate a failure.
    """

    def __init__(self):
        self.calls = []  # every `messages` list passed to generate()
        self.error = None

    def generate(self, messages):
        self.calls.append(messages)
        if self.error:
            raise self.error
        return f"Echo: {messages[-1]['content']}"


@pytest.fixture()
def fake_llm():
    """Replace the real LLM with FakeLLM for the duration of a test.

    FastAPI's dependency_overrides swaps a dependency without changing any
    application code. This is the payoff of injecting LLMService.
    """
    fake = FakeLLM()
    app.dependency_overrides[get_llm_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_llm_service, None)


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
def client(db, fake_llm):
    # Depending on fake_llm means no test can ever call a real LLM by accident.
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
