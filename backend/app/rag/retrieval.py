"""Find the document chunks most relevant to a question.

    question ─► embed ─► FAISS top-k ─► drop weak matches ─► load text from Postgres
"""

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.models.document import DocumentChunk
from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import FaissVectorStore

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: int
    document_id: uuid.UUID
    document_title: str
    page_number: int
    content: str
    score: float


class Retriever:
    def __init__(
        self,
        db: Session,
        embedder: EmbeddingService,
        store: FaissVectorStore,
        settings: Settings,
    ) -> None:
        self.db = db
        self.embedder = embedder
        self.store = store
        self.top_k = settings.rag_top_k
        self.min_score = settings.rag_min_score

    def retrieve(self, question: str) -> list[RetrievedChunk]:
        """Best chunks first. Empty if nothing is relevant enough."""
        if self.store.size == 0:
            return []  # no documents uploaded: skip the embedding call entirely

        hits = self.store.search(self.embedder.embed_query(question), self.top_k)
        logger.info(
            "Retrieval scores: %s (threshold %.2f)",
            ", ".join(f"{hit.score:.2f}" for hit in hits),
            self.min_score,
        )
        hits = [hit for hit in hits if hit.score >= self.min_score]
        if not hits:
            return []

        chunks = self.db.scalars(
            select(DocumentChunk)
            .options(joinedload(DocumentChunk.document))
            .where(DocumentChunk.id.in_([hit.chunk_id for hit in hits]))
        ).all()
        by_id = {chunk.id: chunk for chunk in chunks}

        results = []
        for hit in hits:  # keep FAISS's best-first order
            chunk = by_id.get(hit.chunk_id)
            if chunk is None:
                # Vector exists but its row was deleted (e.g. the index file was
                # not updated). Skipping keeps answers correct; rebuild_index cleans up.
                logger.warning("Chunk %s is in FAISS but not in the database", hit.chunk_id)
                continue
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    document_title=chunk.document.title,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    score=hit.score,
                )
            )
        return results
