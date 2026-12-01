// HR document management (HR & admin only): upload, list, open and delete
// the policy PDFs that the assistant uses to answer questions (RAG).

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../services/api";

const MAX_SIZE_MB = 10; // keep in sync with MAX_UPLOAD_SIZE_MB in backend/.env

function formatSize(bytes) {
  return bytes < 1024 * 1024 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export default function DocumentsPage({ onBack }) {
  const [documents, setDocuments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const fileInputRef = useRef(null);

  const loadDocuments = useCallback(async () => {
    try {
      setDocuments(await api.listDocuments());
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  async function handleUpload(event) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (!file) return;
    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      setError(`File is too large. Maximum size is ${MAX_SIZE_MB} MB.`);
      return;
    }

    setIsUploading(true);
    try {
      const document = await api.uploadDocument(file, title.trim());
      setNotice(
        `"${document.title}" is ready: ${document.page_count} pages split into ${document.chunk_count} searchable chunks.`,
      );
      setFile(null);
      setTitle("");
      fileInputRef.current.value = ""; // clear the native file input
      loadDocuments();
    } catch (err) {
      setError(err.message);
    } finally {
      setIsUploading(false);
    }
  }

  async function handleDelete(document) {
    if (!window.confirm(`Delete "${document.title}"? The assistant will no longer use it.`)) return;
    setError(null);
    setNotice(null);
    try {
      await api.deleteDocument(document.id);
      setNotice(`"${document.title}" was deleted.`);
      loadDocuments();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleOpen(document) {
    try {
      await api.openDocument(document.id);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="documents-page">
      <div className="documents-header">
        <div>
          <h2>HR Policy Documents</h2>
          <p className="muted">The assistant answers policy questions using these documents.</p>
        </div>
        <button className="secondary-btn" onClick={onBack}>
          ← Back to chat
        </button>
      </div>

      <form className="upload-card" onSubmit={handleUpload}>
        <h3>Upload a policy (PDF, max {MAX_SIZE_MB} MB)</h3>
        <div className="upload-row">
          <input
            ref={fileInputRef}
            type="file"
            accept="application/pdf,.pdf"
            onChange={(e) => setFile(e.target.files[0] ?? null)}
            disabled={isUploading}
          />
          <input
            type="text"
            placeholder="Title (optional, defaults to the file name)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            maxLength={255}
            disabled={isUploading}
          />
          <button type="submit" disabled={!file || isUploading}>
            {isUploading ? "Processing…" : "Upload"}
          </button>
        </div>
        {isUploading && (
          <p className="muted">Extracting text, splitting into chunks and creating embeddings…</p>
        )}
      </form>

      {error && (
        <div className="error-banner documents-banner" role="alert">
          <span>{error}</span>
          <button onClick={() => setError(null)} aria-label="Dismiss error">
            ×
          </button>
        </div>
      )}
      {notice && <div className="notice-banner">{notice}</div>}

      {isLoading ? (
        <p className="muted">Loading documents…</p>
      ) : documents.length === 0 ? (
        <p className="muted">No documents yet. Upload an HR policy PDF to get started.</p>
      ) : (
        <table className="documents-table">
          <thead>
            <tr>
              <th>Title</th>
              <th>File</th>
              <th>Pages</th>
              <th>Chunks</th>
              <th>Size</th>
              <th>Uploaded</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => (
              <tr key={doc.id}>
                <td>
                  <button className="link-btn" onClick={() => handleOpen(doc)}>
                    {doc.title}
                  </button>
                </td>
                <td className="muted">{doc.original_filename}</td>
                <td>{doc.page_count}</td>
                <td>{doc.chunk_count}</td>
                <td>{formatSize(doc.size_bytes)}</td>
                <td>{new Date(doc.created_at).toLocaleDateString()}</td>
                <td>
                  <button className="danger-btn" onClick={() => handleDelete(doc)}>
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}
