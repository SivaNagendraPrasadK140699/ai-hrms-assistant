"""Test setup: a throwaway SQLite database and a known API key.

Environment variables are set BEFORE importing the app, so the tests never
touch your real hrms_core database or your real key.
"""

import os
import tempfile

_tmp_dir = tempfile.mkdtemp(prefix="hrms-api-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir}/test.db"
os.environ["HRMS_API_KEY"] = "test-api-key-that-is-at-least-32-characters"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

API_KEY = os.environ["HRMS_API_KEY"]


@pytest.fixture(autouse=True)
def fresh_database():
    # Every test starts with empty tables.
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app, headers={"X-API-Key": API_KEY}) as c:
        yield c


@pytest.fixture
def anonymous_client():
    with TestClient(app) as c:
        yield c


def employee_payload(**overrides) -> dict:
    payload = {
        "first_name": "Ravi",
        "last_name": "Kumar",
        "email": "ravi.kumar@nimbustech.example",
        "department": "Engineering",
        "designation": "Software Engineer",
        "date_of_joining": "2026-01-05",
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def make_employee(client):
    """Create an employee through the API and return the JSON response."""

    def _make(**overrides) -> dict:
        response = client.post("/employees", json=employee_payload(**overrides))
        assert response.status_code == 201, response.text
        return response.json()

    return _make
