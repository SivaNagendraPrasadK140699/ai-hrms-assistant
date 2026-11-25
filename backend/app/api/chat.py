"""Chat & conversation endpoints.

These functions only translate between HTTP and the ChatService:
validate input (Pydantic does it automatically), call the service,
map domain errors to HTTP status codes, and shape the response.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
    MessageOut,
)
from app.services.chat_service import ChatService, ConversationNotFoundError

router = APIRouter(prefix="/api", tags=["chat"])


def get_chat_service(db: Session = Depends(get_db)) -> ChatService:
    return ChatService(db)


@router.post("/chat", response_model=ChatResponse)
def send_message(
    payload: ChatRequest, service: ChatService = Depends(get_chat_service)
) -> ChatResponse:
    """Send a message. Omit `conversation_id` to start a new conversation."""
    try:
        conversation, user_msg, assistant_msg = service.send_message(
            payload.message, payload.conversation_id
        )
    except ConversationNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    return ChatResponse(
        conversation_id=conversation.id,
        user_message=MessageOut.model_validate(user_msg),
        assistant_message=MessageOut.model_validate(assistant_msg),
    )


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(service: ChatService = Depends(get_chat_service)):
    """List conversations, most recently active first."""
    return service.list_conversations()


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: uuid.UUID, service: ChatService = Depends(get_chat_service)
):
    """Get one conversation with all of its messages."""
    try:
        return service.get_conversation(conversation_id)
    except ConversationNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
