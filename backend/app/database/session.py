"""Database engine, session factory and the FastAPI `get_db` dependency.

- engine:        manages the connection pool to PostgreSQL.
- SessionLocal:  creates a Session (one unit of work) per request.
- get_db():      FastAPI dependency that opens a session for a request and
                 always closes it afterwards, even if the request fails.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

# SQLite (used only by the test suite) needs this flag because FastAPI's
# TestClient runs requests in a different thread from the one that created
# the connection. PostgreSQL does not need it.
_connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,  # detect dropped connections before using them
    connect_args=_connect_args,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Tables are created and changed by Alembic migrations, not by the app:
#     alembic upgrade head
