"""API tests for HR document upload / list / download / delete."""

from pathlib import Path

import pytest

from app.core.config import get_settings
from app.models.document import DocumentChunk
from app.models.user import UserRole
from app.rag.embeddings import EmbeddingError

FIXTURE_PDF = (Path(__file__).parent / "fixtures" / "policy_fixture.pdf").read_bytes()


@pytest.fixture()
def hr_headers(create_user, login):
    create_user("hr@example.com", role=UserRole.HR)
    return login("hr@example.com")


def upload(client, headers, data=FIXTURE_PDF, filename="Leave_Policy.pdf", title=None):
    form = {"title": title} if title else {}
    return client.post(
        "/api/documents",
        headers=headers,
        files={"file": (filename, data, "application/pdf")},
        data=form,
    )


# ---- Upload ---------------------------------------------------------------------


def test_hr_can_upload_and_document_is_indexed(client, hr_headers, db, vector_store):
    response = upload(client, hr_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Leave Policy"  # derived from the filename
    assert body["page_count"] == 2
    assert body["chunk_count"] == 2

    # Chunks are in Postgres, vectors are in FAISS, and the file is on disk.
    assert db.query(DocumentChunk).count() == 2
    assert vector_store.size == 2
    assert len(list(get_settings().documents_dir.glob("*.pdf"))) == 1


def test_custom_title_is_used(client, hr_headers):
    response = upload(client, hr_headers, title="  Leave Policy 2026  ")
    assert response.json()["title"] == "Leave Policy 2026"


def test_admin_can_upload(client, create_user, login):
    create_user("admin@example.com", role=UserRole.ADMIN)
    assert upload(client, login("admin@example.com")).status_code == 201


def test_employee_cannot_upload_list_or_delete(client, auth_headers, hr_headers):
    document_id = upload(client, hr_headers).json()["id"]

    assert upload(client, auth_headers).status_code == 403
    assert client.get("/api/documents", headers=auth_headers).status_code == 403
    assert client.delete(f"/api/documents/{document_id}", headers=auth_headers).status_code == 403


def test_upload_requires_login(client):
    assert upload(client, headers={}).status_code == 401


def test_duplicate_file_is_rejected(client, hr_headers):
    upload(client, hr_headers)

    response = upload(client, hr_headers, filename="renamed_copy.pdf")

    assert response.status_code == 409
    assert "already uploaded" in response.json()["detail"]


@pytest.mark.parametrize(
    "data, filename",
    [
        (FIXTURE_PDF, "policy.docx"),  # wrong extension
        (b"MZ\x90\x00 not a pdf", "fake.pdf"),  # renamed executable
        (b"%PDF-1.7 broken", "broken.pdf"),  # PDF header but corrupt
    ],
    ids=["wrong-extension", "not-pdf-bytes", "corrupt-pdf"],
)
def test_invalid_files_are_rejected(client, hr_headers, vector_store, data, filename):
    response = upload(client, hr_headers, data=data, filename=filename)

    assert response.status_code == 422
    assert vector_store.size == 0


def test_too_large_file_is_rejected(client, hr_headers, vector_store, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_size_mb", 1)
    just_over_1_mb = FIXTURE_PDF + b"\0" * (1024 * 1024)

    response = upload(client, hr_headers, data=just_over_1_mb)

    assert response.status_code == 413
    assert vector_store.size == 0


def test_embedding_failure_leaves_nothing_behind(client, hr_headers, fake_embedder, db, vector_store):
    fake_embedder.error = EmbeddingError()

    response = upload(client, hr_headers)

    assert response.status_code == 503
    assert client.get("/api/documents", headers=hr_headers).json() == []
    assert db.query(DocumentChunk).count() == 0
    assert vector_store.size == 0
    assert not list(get_settings().documents_dir.glob("*.pdf"))


# ---- List / download / delete ------------------------------------------------------


def test_list_documents(client, hr_headers):
    upload(client, hr_headers, title="Leave Policy")

    documents = client.get("/api/documents", headers=hr_headers).json()

    assert [d["title"] for d in documents] == ["Leave Policy"]


def test_any_logged_in_user_can_download_the_pdf(client, hr_headers, auth_headers):
    document_id = upload(client, hr_headers).json()["id"]

    response = client.get(f"/api/documents/{document_id}/file", headers=auth_headers)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == FIXTURE_PDF


def test_delete_removes_rows_vectors_and_file(client, hr_headers, db, vector_store):
    document_id = upload(client, hr_headers).json()["id"]

    response = client.delete(f"/api/documents/{document_id}", headers=hr_headers)

    assert response.status_code == 204
    assert db.query(DocumentChunk).count() == 0
    assert vector_store.size == 0
    assert not list(get_settings().documents_dir.glob("*.pdf"))
    assert client.get(f"/api/documents/{document_id}/file", headers=hr_headers).status_code == 404


def test_same_file_can_be_uploaded_again_after_delete(client, hr_headers):
    document_id = upload(client, hr_headers).json()["id"]
    client.delete(f"/api/documents/{document_id}", headers=hr_headers)

    assert upload(client, hr_headers).status_code == 201
