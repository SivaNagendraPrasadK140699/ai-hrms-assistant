"""Rebuild the FAISS index from the chunks stored in PostgreSQL.

Usage (from the backend/ folder, with the venv active):
    python -m app.scripts.rebuild_index

When to run it:
- after changing EMBEDDING_MODEL (old vectors are incompatible),
- if data/faiss.index was deleted or corrupted,
- to remove stale vectors left behind by an interrupted delete.

Stop the backend first: it keeps its own copy of the index in memory.
"""

import sys
import time

from sqlalchemy import select

from app.core.config import get_settings
from app.core.errors import AIServiceError
from app.core.logging import setup_logging
from app.database.session import SessionLocal
from app.models.document import DocumentChunk
from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import FaissVectorStore

BATCH = 256  # chunks loaded from the database per round


def main() -> None:
    setup_logging("INFO")
    settings = get_settings()
    embedder = EmbeddingService(settings)
    store = FaissVectorStore(settings.faiss_index_path)
    started = time.perf_counter()

    with SessionLocal() as db:
        chunks = list(db.scalars(select(DocumentChunk).order_by(DocumentChunk.id)))
        print(f"Re-embedding {len(chunks)} chunks with {settings.embedding_model}...")

        store.reset()
        try:
            for start in range(0, len(chunks), BATCH):
                batch = chunks[start : start + BATCH]
                vectors = embedder.embed([chunk.content for chunk in batch])
                store.add([chunk.id for chunk in batch], vectors)
                print(f"  {min(start + BATCH, len(chunks))}/{len(chunks)}")
        except AIServiceError as exc:
            sys.exit(f"FAILED: {exc.user_message} See the log above for details.")

    print(f"Done: {store.size} vectors in {time.perf_counter() - started:.1f}s -> {store.index_path}")


if __name__ == "__main__":
    main()
