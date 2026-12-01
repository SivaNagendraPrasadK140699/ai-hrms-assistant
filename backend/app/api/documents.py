"""HR policy document endpoints.

- Upload / list / delete: HR and admins only.
- Download a PDF: any logged-in user (employees open cited sources).
"""

import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.errors import AIServiceError
from app.database.session import get_db
from app.models.user import User, UserRole
from app.rag.embeddings import EmbeddingService, get_embedding_service
from app.rag.ingestion import DocumentProcessingError
from app.rag.vector_store import FaissVectorStore, get_vector_store
from app.schemas.document import DocumentOut
from app.services.document_service import (
    DocumentNotFoundError,
    DocumentService,
    DuplicateDocumentError,
    FileTooLargeError,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])

require_document_manager = require_roles(UserRole.HR, UserRole.ADMIN)


def get_document_service(
    db: Session = Depends(get_db),
    embedder: EmbeddingService = Depends(get_embedding_service),
    store: FaissVectorStore = Depends(get_vector_store),
) -> DocumentService:
    return DocumentService(db, embedder, store, get_settings())


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(..., description="HR policy PDF"),
    title: str | None = Form(default=None, max_length=255),
    current_user: User = Depends(require_document_manager),
    service: DocumentService = Depends(get_document_service),
):
    """Upload a PDF: extract text, chunk, embed and index it for RAG."""
    # Read at most one byte more than the limit, so a huge upload is detected
    # without loading the whole file into memory.
    max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)

    try:
        return service.upload(file.filename or "upload.pdf", data, current_user, title)
    except FileTooLargeError as exc:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc))
    except DocumentProcessingError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    except DuplicateDocumentError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc))
    except AIServiceError as exc:
        raise HTTPException(exc.status_code, detail=exc.user_message)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    _: User = Depends(require_document_manager),
    service: DocumentService = Depends(get_document_service),
):
    """All uploaded documents, newest first."""
    return service.list_documents()


@router.get("/{document_id}/file")
def download_document(
    document_id: uuid.UUID,
    _: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> FileResponse:
    """The original PDF, so users can open a cited source."""
    try:
        document = service.get_document(document_id)
        path = service.get_file_path(document_id)
    except DocumentNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Document not found")
    # "inline" = show in the browser's PDF viewer instead of forcing a download.
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=document.original_filename,
        content_disposition_type="inline",
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    _: User = Depends(require_document_manager),
    service: DocumentService = Depends(get_document_service),
) -> Response:
    """Delete a document, its chunks and its vectors."""
    try:
        service.delete(document_id)
    except DocumentNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Document not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
