"""Shared pytest fixtures.

We point DATABASE_URL at a throwaway SQLite file BEFORE importing the app,
so tests never touch your real PostgreSQL database.
"""

import os
import tempfile

_tmp_dir = tempfile.mkdtemp(prefix="hrms-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir}/test.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.base import Base  # noqa: E402
from app.database.session import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    """A TestClient with a fresh, empty database for every test."""
    with TestClient(app) as test_client:  # `with` runs the startup (lifespan) code
        yield test_client
    Base.metadata.drop_all(bind=engine)
