"""Chat & conversation endpoints (login required).

These functions only translate between HTTP and the ChatService:
validate input (Pydantic does it automatically), call the service,
map domain errors to HTTP status codes, and shape the response.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import AIServiceError
from app.database.session import get_db
from app.llm.llm_service import LLMService, get_llm_service
from app.models.user import User
from app.rag.embeddings import EmbeddingService, get_embedding_service
from app.rag.retrieval import Retriever
from app.rag.vector_store import FaissVectorStore, get_vector_store
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
    MessageOut,
)
from app.services.chat_service import ChatService, ConversationNotFoundError

router = APIRouter(prefix="/api", tags=["chat"])


def get_chat_service(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    llm: LLMService = Depends(get_llm_service),
    embedder: EmbeddingService = Depends(get_embedding_service),
    store: FaissVectorStore = Depends(get_vector_store),
) -> ChatService:
    # The service is created for ONE user, so every query it runs is
    # automatically limited to that user's conversations.
    retriever = Retriever(db, embedder, store, get_settings())
    return ChatService(db, current_user, llm, retriever)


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
    except AIServiceError as exc:
        # LLM or embedding failure. Details are already logged where it was
        # raised; the user gets a safe message.
        raise HTTPException(exc.status_code, detail=exc.user_message)

    return ChatResponse(
        conversation_id=conversation.id,
        user_message=MessageOut.model_validate(user_msg),
        assistant_message=MessageOut.model_validate(assistant_msg),
    )


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(service: ChatService = Depends(get_chat_service)):
    """List the current user's conversations, most recently active first."""
    return service.list_conversations()


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: uuid.UUID, service: ChatService = Depends(get_chat_service)
):
    """Get one of the current user's conversations with all of its messages."""
    try:
        return service.get_conversation(conversation_id)
    except ConversationNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
