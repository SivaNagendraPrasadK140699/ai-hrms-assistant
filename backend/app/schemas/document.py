"""Schemas for the HR document API."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    original_filename: str
    size_bytes: int
    page_count: int
    chunk_count: int
    created_at: datetime
