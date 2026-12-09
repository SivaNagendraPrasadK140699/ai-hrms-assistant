"""Business logic for conversations and messages.

Routes call this service; the service talks to the database, the retriever
(RAG) and the LLM. Routes never touch these directly, which keeps HTTP
concerns and business rules apart.

A ChatService instance acts for ONE user. Every query filters by that user,
so one user can never read or write another user's conversations.
"""

import logging
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.llm.llm_service import ChatMessage, LLMService
from app.llm.prompts import build_system_prompt, build_user_message
from app.models.conversation import Conversation, Message, MessageRole, utcnow
from app.models.user import User
from app.rag.retrieval import RetrievedChunk, Retriever

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 60


class ConversationNotFoundError(Exception):
    """The conversation does not exist OR belongs to someone else.

    Both cases are deliberately reported the same way (HTTP 404), so a user
    cannot probe which conversation ids exist.
    """


class ChatService:
    def __init__(
        self, db: Session, user: User, llm: LLMService, retriever: Retriever | None = None
    ) -> None:
        self.db = db
        self.user = user
        self.llm = llm
        self.retriever = retriever

    # ---- Public API -------------------------------------------------------

    def send_message(
        self, text: str, conversation_id: uuid.UUID | None = None
    ) -> tuple[Conversation, Message, Message]:
        """Retrieve policy excerpts, ask the LLM, then store both messages.

        Raises AIServiceError (LLM or embeddings failed). In that case NOTHING
        is saved: the AI calls happen before anything is written.
        """
        conversation = self.get_conversation(conversation_id) if conversation_id else None

        # 1. RAG: find relevant HR policy excerpts (empty if none match).
        excerpts = self.retriever.retrieve(text) if self.retriever else []

        # 2. Ask the LLM. Database untouched so far.
        reply_text = self.llm.generate(self._build_llm_messages(conversation, text, excerpts))

        # 3. Success: save everything in one transaction.
        if conversation is None:
            conversation = Conversation(user_id=self.user.id, title=self._make_title(text))
            self.db.add(conversation)
            logger.info("User %s started a new conversation", self.user.id)

        user_message = Message(conversation=conversation, role=MessageRole.USER, content=text)
        assistant_message = Message(
            conversation=conversation,
            role=MessageRole.ASSISTANT,
            content=reply_text,
            sources=_cited_sources(reply_text, excerpts) or None,
        )
        self.db.add_all([user_message, assistant_message])
        conversation.updated_at = utcnow()  # so the sidebar shows recent chats first
        self.db.commit()

        logger.info(
            "Saved message pair in conversation %s (%d excerpts used)",
            conversation.id,
            len(excerpts),
        )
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
        self,
        conversation: Conversation | None,
        new_text: str,
        excerpts: list[RetrievedChunk],
    ) -> list[ChatMessage]:
        """System prompt + recent history + the new message (with excerpts).

        LLMs are stateless: they remember nothing between calls. "Memory" works
        because we resend the recent conversation every time, newest messages
        first until the count or character budget runs out.
        """
        settings = get_settings()
        max_count = settings.llm_max_history_messages
        # Careful: items[-0:] is the WHOLE list in Python, hence the explicit check.
        recent = conversation.messages[-max_count:] if conversation and max_count else []

        kept: list[ChatMessage] = []
        budget = settings.llm_max_history_chars
        for message in reversed(recent):  # newest first
            budget -= len(message.content)
            if budget < 0:
                break
            kept.append({"role": message.role.value, "content": message.content})
        history = list(reversed(kept))  # back to chronological order

        return [
            {"role": "system", "content": build_system_prompt(self.user)},
            *history,
            {"role": "user", "content": build_user_message(new_text, excerpts)},
        ]


def _cited_sources(reply: str, excerpts: list[RetrievedChunk]) -> list[dict]:
    """The sources to show under the reply, one per document page.

    If the model cited excerpts like "[2]", show only those. Small models do
    not always cite, so if it cited none, show every excerpt it was given.
    """
    if not excerpts:
        return []
    # Models write citations as [1], and some as 【1】 (full-width brackets).
    cited = {
        int(n) for n in re.findall(r"[\[【](\d+)[\]】]", reply) if 1 <= int(n) <= len(excerpts)
    }
    chosen = [c for i, c in enumerate(excerpts, start=1) if not cited or i in cited]

    sources: list[dict] = []
    seen: set[tuple] = set()
    for chunk in chosen:
        key = (chunk.document_id, chunk.page_number)
        if key not in seen:
            seen.add(key)
            sources.append(
                {
                    "document_id": str(chunk.document_id),
                    "title": chunk.document_title,
                    "page": chunk.page_number,
                }
            )
    return sources
