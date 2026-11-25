"""Business logic for conversations and messages.

Routes call this service; the service talks to the database. Routes never
touch the ORM directly, which keeps HTTP concerns and business rules apart.
"""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message, MessageRole, utcnow

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 60


class ConversationNotFoundError(Exception):
    """Raised when a conversation id does not exist."""


class ChatService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---- Public API -------------------------------------------------------

    def send_message(
        self, text: str, conversation_id: uuid.UUID | None = None
    ) -> tuple[Conversation, Message, Message]:
        """Store the user's message, generate a reply, store it, return all three."""
        if conversation_id is None:
            conversation = Conversation(title=self._make_title(text))
            self.db.add(conversation)
            logger.info("Starting new conversation")
        else:
            conversation = self.get_conversation(conversation_id)

        user_message = Message(conversation=conversation, role=MessageRole.USER, content=text)
        self.db.add(user_message)

        reply_text = self._generate_reply(conversation, text)
        assistant_message = Message(
            conversation=conversation, role=MessageRole.ASSISTANT, content=reply_text
        )
        self.db.add(assistant_message)

        conversation.updated_at = utcnow()  # so the sidebar shows recent chats first
        self.db.commit()

        logger.info("Saved message pair in conversation %s", conversation.id)
        return conversation, user_message, assistant_message

    def list_conversations(self) -> list[Conversation]:
        stmt = select(Conversation).order_by(Conversation.updated_at.desc())
        return list(self.db.scalars(stmt))

    def get_conversation(self, conversation_id: uuid.UUID) -> Conversation:
        conversation = self.db.get(Conversation, conversation_id)
        if conversation is None:
            raise ConversationNotFoundError(str(conversation_id))
        return conversation

    # ---- Internals --------------------------------------------------------

    @staticmethod
    def _make_title(text: str) -> str:
        first_line = text.strip().splitlines()[0]
        if len(first_line) <= TITLE_MAX_LENGTH:
            return first_line
        return first_line[: TITLE_MAX_LENGTH - 1].rstrip() + "…"

    def _generate_reply(self, conversation: Conversation, text: str) -> str:
        """PHASE 1 PLACEHOLDER.

        Phase 2 replaces this body with a call to the LLM service, passing the
        conversation history. Nothing else in the app needs to change.
        """
        return (
            f'You said: "{text}"\n\n'
            "(This is a placeholder reply. The AI assistant will be connected in Phase 2.)"
        )
