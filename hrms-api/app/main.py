"""Mock HRMS API: a stand-in for a company's real HRMS system.

It owns the employee, onboarding and leave data. The MCP server (Phase 4B)
calls it over HTTP; replacing it with a real HRMS later only changes the
MCP server's HRMS_API_URL and HRMS_API_KEY.

Run (from the hrms-api/ folder):  uvicorn app.main:app --reload --port 8001
Swagger UI: http://localhost:8001/docs
"""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import employees, health
from app.config import get_settings
from app.errors import HRMSError

settings = get_settings()
logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)

app = FastAPI(title=settings.app_name, version="0.1.0")


@app.exception_handler(HRMSError)
async def handle_hrms_error(_: Request, exc: HRMSError) -> JSONResponse:
    # One place that turns every business error into {"detail": "..."},
    # the same shape FastAPI uses for its own errors.
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


app.include_router(health.router)
app.include_router(employees.router)
