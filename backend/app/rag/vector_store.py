"""FAISS vector index, persisted to a single file.

FAISS stores only vectors and their 64-bit integer ids (= DocumentChunk.id).
It knows nothing about text, documents or pages; Postgres holds those.

Index type: IndexIDMap2(IndexFlatIP)
- FlatIP: compares the query with EVERY stored vector using the inner (dot)
  product. With normalised vectors that is cosine similarity. "Flat" means
  exact search with no approximation: perfectly fine up to ~100k chunks.
- IDMap2: lets us attach our own ids and remove vectors by id.
"""

import logging
import os
import threading
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class VectorStoreError(Exception):
    pass


@dataclass(frozen=True)
class SearchHit:
    chunk_id: int
    score: float  # cosine similarity: 1 = same meaning, ~0 = unrelated


class FaissVectorStore:
    def __init__(self, index_path: Path) -> None:
        self.index_path = index_path
        # FastAPI runs our sync routes in a thread pool, so two requests could
        # modify the index at the same moment. FAISS is not safe for that, so
        # every access goes through this lock.
        self._lock = threading.RLock()
        self._index: faiss.Index | None = self._load()

    # ---- Public API ----------------------------------------------------------

    @property
    def size(self) -> int:
        with self._lock:
            return self._index.ntotal if self._index is not None else 0

    def add(self, ids: list[int], vectors: np.ndarray) -> None:
        if len(ids) != len(vectors):
            raise ValueError("ids and vectors must have the same length")
        with self._lock:
            if self._index is None:
                # The first add decides the dimension (384 for all-minilm).
                self._index = faiss.IndexIDMap2(faiss.IndexFlatIP(vectors.shape[1]))
            elif self._index.d != vectors.shape[1]:
                raise VectorStoreError(
                    f"Embedding size changed ({self._index.d} -> {vectors.shape[1]}). "
                    "Did you change EMBEDDING_MODEL? Run: python -m app.scripts.rebuild_index"
                )
            self._index.add_with_ids(vectors, np.asarray(ids, dtype="int64"))
            self._save()

    def remove(self, ids: list[int]) -> None:
        with self._lock:
            if self._index is None or not ids:
                return
            removed = self._index.remove_ids(np.asarray(ids, dtype="int64"))
            self._save()
            logger.info("Removed %d vector(s) from the index", removed)

    def search(self, query_vector: np.ndarray, k: int) -> list[SearchHit]:
        with self._lock:
            if self._index is None or self._index.ntotal == 0:
                return []
            if self._index.d != query_vector.shape[1]:
                raise VectorStoreError(
                    "Query embedding size does not match the index. Run rebuild_index."
                )
            scores, ids = self._index.search(query_vector, min(k, self._index.ntotal))
        # FAISS pads missing results with id -1.
        return [
            SearchHit(chunk_id=int(chunk_id), score=float(score))
            for chunk_id, score in zip(ids[0], scores[0])
            if chunk_id != -1
        ]

    def reset(self) -> None:
        """Remove everything (used by rebuild_index and tests)."""
        with self._lock:
            self._index = None
            self.index_path.unlink(missing_ok=True)

    # ---- Persistence -----------------------------------------------------------

    def _load(self) -> faiss.Index | None:
        if not self.index_path.exists():
            logger.info("No FAISS index at %s yet; it will be created on first upload", self.index_path)
            return None
        index = faiss.read_index(str(self.index_path))
        logger.info("Loaded FAISS index with %d vectors from %s", index.ntotal, self.index_path)
        return index

    def _save(self) -> None:
        """Write to a temp file, then rename. The rename is atomic, so a crash
        mid-write can never leave a half-written, corrupt index file."""
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.index_path.with_suffix(".tmp")
        faiss.write_index(self._index, str(tmp_path))
        os.replace(tmp_path, self.index_path)


@lru_cache
def get_vector_store() -> FaissVectorStore:
    """One shared index for the whole process, loaded from disk once."""
    return FaissVectorStore(get_settings().faiss_index_path)
