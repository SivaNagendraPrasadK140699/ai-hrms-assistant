"""Import every model here so `Base.metadata` knows about all tables
(Alembic reads Base.metadata to compare models with the database)."""

from app.models.conversation import Conversation, Message, MessageRole
from app.models.document import Document, DocumentChunk
from app.models.user import User, UserRole

__all__ = [
    "Conversation",
    "Document",
    "DocumentChunk",
    "Message",
    "MessageRole",
    "User",
    "UserRole",
]
