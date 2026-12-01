"""Upload, list and delete HR policy documents (the RAG knowledge base).

Upload pipeline (cheap checks first, writes last):
    1. validate (size, really a PDF, not a duplicate)
    2. extract text and chunk it        <- may fail: nothing written yet
    3. embed all chunks                 <- may fail: nothing written yet
    4. write: DB rows (flush to get ids) -> PDF file -> FAISS vectors -> commit
       If any write fails, the earlier ones are rolled back.
"""

import hashlib
import logging
import re
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.document import Document, DocumentChunk
from app.models.user import User
from app.rag.embeddings import EmbeddingService
from app.rag.ingestion import DocumentProcessingError, chunk_pages, extract_pages
from app.rag.vector_store import FaissVectorStore

logger = logging.getLogger(__name__)


class DocumentNotFoundError(Exception):
    pass


class DuplicateDocumentError(Exception):
    pass


class FileTooLargeError(ValueError):
    pass


class DocumentService:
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
        self.settings = settings

    # ---- Upload --------------------------------------------------------------

    def upload(
        self, filename: str, data: bytes, uploaded_by: User, title: str | None = None
    ) -> Document:
        self._validate(filename, data)

        content_hash = hashlib.sha256(data).hexdigest()
        existing = self.db.scalar(select(Document).where(Document.content_hash == content_hash))
        if existing is not None:
            raise DuplicateDocumentError(f'This file is already uploaded as "{existing.title}".')

        pages = extract_pages(data)
        drafts = chunk_pages(pages, self.settings.chunk_size, self.settings.chunk_overlap)
        vectors = self.embedder.embed([draft.content for draft in drafts])

        document = Document(
            id=uuid.uuid4(),
            title=(title or "").strip() or _title_from_filename(filename),
            original_filename=Path(filename).name[:255],
            content_hash=content_hash,
            size_bytes=len(data),
            page_count=len(pages),
            chunk_count=len(drafts),
            uploaded_by_id=uploaded_by.id,
        )
        document.stored_filename = f"{document.id}.pdf"
        document.chunks = [
            DocumentChunk(chunk_index=i, page_number=d.page_number, content=d.content)
            for i, d in enumerate(drafts)
        ]
        self.db.add(document)
        self.db.flush()  # sends the INSERTs, so each chunk gets its integer id
        chunk_ids = [chunk.id for chunk in document.chunks]

        file_path = self._file_path(document)
        vectors_added = False
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_bytes(data)
            self.store.add(chunk_ids, vectors)
            vectors_added = True
            self.db.commit()
        except Exception:
            logger.exception("Saving document %r failed; undoing partial writes", filename)
            self.db.rollback()
            if vectors_added:
                self.store.remove(chunk_ids)
            file_path.unlink(missing_ok=True)
            raise

        logger.info(
            "Indexed %r: %d pages, %d chunks (user %s)",
            document.title,
            document.page_count,
            document.chunk_count,
            uploaded_by.id,
        )
        return document

    def _validate(self, filename: str, data: bytes) -> None:
        max_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise FileTooLargeError(
                f"File is too large. Maximum size is {self.settings.max_upload_size_mb} MB."
            )
        if not filename.lower().endswith(".pdf"):
            raise DocumentProcessingError("Only PDF files are supported.")
        # Check the actual bytes, not just the name: every PDF starts with
        # "%PDF-". A renamed .exe or .docx is rejected here.
        if not data.startswith(b"%PDF-"):
            raise DocumentProcessingError("The file is not a valid PDF.")

    # ---- Read / delete ----------------------------------------------------------

    def list_documents(self) -> list[Document]:
        return list(self.db.scalars(select(Document).order_by(Document.created_at.desc())))

    def get_document(self, document_id: uuid.UUID) -> Document:
        document = self.db.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError(str(document_id))
        return document

    def get_file_path(self, document_id: uuid.UUID) -> Path:
        path = self._file_path(self.get_document(document_id))
        if not path.exists():
            raise DocumentNotFoundError(f"File for {document_id} is missing on disk")
        return path

    def delete(self, document_id: uuid.UUID) -> None:
        document = self.get_document(document_id)
        chunk_ids = [chunk.id for chunk in document.chunks]
        file_path = self._file_path(document)

        self.db.delete(document)  # chunks are deleted with it (cascade)
        self.db.commit()
        # The database is the source of truth, so it is updated first. If the
        # next step failed, the leftover vectors would point at missing chunks,
        # which retrieval skips safely (and rebuild_index removes).
        self.store.remove(chunk_ids)
        file_path.unlink(missing_ok=True)
        logger.info("Deleted document %r (%d chunks)", document.title, len(chunk_ids))

    def _file_path(self, document: Document) -> Path:
        return self.settings.documents_dir / document.stored_filename


def _title_from_filename(filename: str) -> str:
    """'HR_Leave-Policy_2026.pdf' -> 'HR Leave Policy 2026'"""
    stem = Path(filename).stem
    return re.sub(r"[_\-]+", " ", stem).strip()[:255] or "Untitled document"
