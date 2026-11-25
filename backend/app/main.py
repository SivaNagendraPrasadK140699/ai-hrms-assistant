"""FastAPI application entry point.

Run with:  uvicorn app.main:app --reload   (from the backend/ folder)
Swagger UI: http://localhost:8000/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, health
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.database.session import init_db

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Code before `yield` runs once at startup; code after it runs at shutdown.
    logger.info("Starting %s (%s)", settings.app_name, settings.environment)
    try:
        init_db()
    except Exception:
        logger.exception(
            "Could not initialise the database. Is PostgreSQL running and is "
            "DATABASE_URL in backend/.env correct?"
        )
        raise
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

    # CORS: the browser blocks JS on http://localhost:5173 from calling
    # http://localhost:8000 unless the API explicitly allows that origin.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(chat.router)
    return app


app = create_app()
