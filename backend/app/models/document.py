"""HR policy documents and their text chunks (the RAG knowledge base).

Document 1 ──< DocumentChunk
- The PDF file itself is stored on disk (settings.documents_dir).
- Each chunk's TEXT is stored here; its VECTOR is stored in the FAISS index.
  The chunk's integer `id` is also its FAISS vector id, which links the two.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.conversation import utcnow

if TYPE_CHECKING:
    from app.models.user import User

# FAISS ids are 64-bit integers -> BIGINT in PostgreSQL. SQLite (tests) only
# auto-increments a column declared exactly as INTEGER, hence the variant.
ChunkId = BigInteger().with_variant(Integer, "sqlite")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255))
    original_filename: Mapped[str] = mapped_column(String(255))
    # Name on disk: "<uuid>.pdf". Never the user's filename (avoids path tricks).
    stored_filename: Mapped[str] = mapped_column(String(255))
    # SHA-256 of the file bytes; unique, so the same PDF cannot be indexed twice.
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer)
    chunk_count: Mapped[int] = mapped_column(Integer)
    # SET NULL: deleting a user account must not delete company policies.
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    uploaded_by: Mapped["User | None"] = relationship()
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentChunk.chunk_index",
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(ChunkId, primary_key=True, autoincrement=True)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer)  # order within the document
    page_number: Mapped[int] = mapped_column(Integer)  # 1-based, for citations
    content: Mapped[str] = mapped_column(Text)

    document: Mapped[Document] = relationship(back_populates="chunks")
