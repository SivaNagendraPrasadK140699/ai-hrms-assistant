"""Business logic for conversations and messages.

Routes call this service; the service talks to the database and the LLM.
Routes never touch the ORM or the LLM directly, which keeps HTTP concerns
and business rules apart.

A ChatService instance acts for ONE user. Every query filters by that user,
so one user can never read or write another user's conversations.
"""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.llm.llm_service import ChatMessage, LLMService
from app.llm.prompts import build_system_prompt
from app.models.conversation import Conversation, Message, MessageRole, utcnow
from app.models.user import User

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 60


class ConversationNotFoundError(Exception):
    """The conversation does not exist OR belongs to someone else.

    Both cases are deliberately reported the same way (HTTP 404), so a user
    cannot probe which conversation ids exist.
    """


class ChatService:
    def __init__(self, db: Session, user: User, llm: LLMService) -> None:
        self.db = db
        self.user = user
        self.llm = llm

    # ---- Public API -------------------------------------------------------

    def send_message(
        self, text: str, conversation_id: uuid.UUID | None = None
    ) -> tuple[Conversation, Message, Message]:
        """Ask the LLM for a reply, then store the user's message and the reply.

        Raises LLMError if the LLM fails. In that case NOTHING is saved: the
        LLM is called before anything is written, so there is nothing to undo.
        """
        conversation = self.get_conversation(conversation_id) if conversation_id else None

        # 1. Ask the LLM (slow, may fail). Database untouched so far.
        reply_text = self.llm.generate(self._build_llm_messages(conversation, text))

        # 2. Success: save everything in one transaction.
        if conversation is None:
            conversation = Conversation(user_id=self.user.id, title=self._make_title(text))
            self.db.add(conversation)
            logger.info("User %s started a new conversation", self.user.id)

        user_message = Message(conversation=conversation, role=MessageRole.USER, content=text)
        assistant_message = Message(
            conversation=conversation, role=MessageRole.ASSISTANT, content=reply_text
        )
        self.db.add_all([user_message, assistant_message])
        conversation.updated_at = utcnow()  # so the sidebar shows recent chats first
        self.db.commit()

        logger.info("Saved message pair in conversation %s", conversation.id)
        return conversation, user_message, assistant_message

    def list_conversations(self) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == self.user.id)
            .order_by(Conversation.updated_at.desc())
        )
        return list(self.db.scalars(stmt))

    def get_conversation(self, conversation_id: uuid.UUID) -> Conversation:
        stmt = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == self.user.id,
        )
        conversation = self.db.scalar(stmt)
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

    def _build_llm_messages(
        self, conversation: Conversation | None, new_text: str
    ) -> list[ChatMessage]:
        """Build the full prompt: system prompt + recent history + new message.

        LLMs are stateless: they remember nothing between calls. "Memory" works
        because we resend the recent conversation every time. We keep only the
        last N messages so the prompt fits the model's context window and
        stays fast (and cheap, on paid APIs).
        """
        messages: list[ChatMessage] = [
            {"role": "system", "content": build_system_prompt(self.user)}
        ]

        max_history = get_settings().llm_max_history_messages
        if conversation is not None and max_history > 0:
            for message in conversation.messages[-max_history:]:
                messages.append({"role": message.role.value, "content": message.content})

        messages.append({"role": "user", "content": new_text})
        return messages
