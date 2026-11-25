"""Import every model here so `Base.metadata` knows about all tables."""

from app.models.conversation import Conversation, Message, MessageRole

__all__ = ["Conversation", "Message", "MessageRole"]
