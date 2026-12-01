"""Request/response schemas for the chat API (the JSON contract with React)."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.conversation import MessageRole

MAX_MESSAGE_LENGTH = 4000

# Whitespace is stripped first, so "   " fails the min_length check.
MessageText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_LENGTH),
]


class ChatRequest(BaseModel):
    message: MessageText
    # None means "start a new conversation".
    conversation_id: uuid.UUID | None = None


class SourceOut(BaseModel):
    """A document page an assistant reply was based on (a citation)."""

    document_id: uuid.UUID
    title: str
    page: int


class MessageOut(BaseModel):
    # from_attributes lets Pydantic read values from a SQLAlchemy object.
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    sources: list[SourceOut] | None = None
    created_at: datetime


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    user_message: MessageOut
    assistant_message: MessageOut


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessageOut]
