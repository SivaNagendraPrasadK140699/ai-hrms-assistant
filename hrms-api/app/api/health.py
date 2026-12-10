from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    """Public (no API key): used by people, Docker and the MCP server to check the API is up."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}
