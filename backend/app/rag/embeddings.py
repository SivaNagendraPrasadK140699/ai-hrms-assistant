"""Turn text into embedding vectors via any OpenAI-compatible /v1/embeddings API.

An embedding is a list of numbers (384 for all-MiniLM-L6-v2) that captures
the MEANING of a text: texts about similar things get similar vectors, even
when they share no words ("maternity leave" ~ "time off after having a baby").

Vectors are L2-normalised (scaled to length 1). For unit vectors the dot
product equals cosine similarity, which is what our FAISS index computes.
"""

import logging
import time
from functools import lru_cache

import faiss
import numpy as np
import openai
from openai import OpenAI

from app.core.config import Settings, get_settings
from app.core.errors import AIServiceError

logger = logging.getLogger(__name__)


class EmbeddingError(AIServiceError):
    user_message = "The document search service is unavailable right now. Please try again shortly."


class EmbeddingService:
    def __init__(self, settings: Settings, client: OpenAI | None = None) -> None:
        self.model = settings.embedding_model
        self.batch_size = settings.embedding_batch_size
        self.client = client or OpenAI(
            base_url=settings.embedding_base_url,
            api_key=settings.embedding_api_key.get_secret_value(),
            timeout=settings.embedding_timeout_seconds,
            max_retries=1,
        )

    def embed(self, texts: list[str]) -> np.ndarray:
        """Return a float32 array of shape (len(texts), dimension), normalised."""
        if not texts:
            raise ValueError("embed() needs at least one text")

        started = time.perf_counter()
        vectors: list[list[float]] = []
        # Send in batches: one request per chunk would be slow, one request
        # for a 500-chunk handbook could be too large.
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            vectors.extend(self._embed_batch(batch))

        array = np.asarray(vectors, dtype="float32")
        faiss.normalize_L2(array)  # in place: every row now has length 1
        logger.info(
            "Embedded %d text(s) with %s in %.1fs",
            len(texts),
            self.model,
            time.perf_counter() - started,
        )
        return array

    def embed_query(self, text: str) -> np.ndarray:
        """Embed one question: shape (1, dimension)."""
        return self.embed([text])

    def _embed_batch(self, batch: list[str]) -> list[list[float]]:
        try:
            response = self.client.embeddings.create(model=self.model, input=batch)
        except openai.NotFoundError as exc:
            logger.error(
                "Embedding model %r not found (for Ollama run: ollama pull %s): %s",
                self.model,
                self.model,
                exc,
            )
            raise EmbeddingError() from exc
        except openai.APIError as exc:  # connection, timeout, HTTP errors...
            logger.error("Embedding request failed: %s", exc)
            raise EmbeddingError() from exc

        if len(response.data) != len(batch):
            logger.error("Expected %d embeddings, got %d", len(batch), len(response.data))
            raise EmbeddingError()
        # The API may return items out of order; `index` says which input each belongs to.
        return [item.embedding for item in sorted(response.data, key=lambda item: item.index)]


@lru_cache
def get_embedding_service() -> EmbeddingService:
    """FastAPI dependency: one shared instance (reuses HTTP connections)."""
    return EmbeddingService(get_settings())
