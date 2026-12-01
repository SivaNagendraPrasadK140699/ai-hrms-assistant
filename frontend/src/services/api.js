// The ONLY module that knows about URLs, fetch() and the auth token.
// Components and hooks call these functions instead of fetch() directly.

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const TOKEN_KEY = "hrms_access_token";

// ---- Token storage -----------------------------------------------------------
// localStorage keeps you logged in across page reloads. Trade-off: any script
// running on the page (e.g. via an XSS bug) could read it. Phase 6 can move
// the token into an httpOnly cookie that JavaScript cannot read.
export const tokenStorage = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

// AuthContext registers a callback here, so that ANY request that gets a 401
// (expired or invalid token) logs the user out in one central place.
let onUnauthorized = null;
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

// ---- Core request helper -----------------------------------------------------

async function request(path, { auth = true, raw = false, ...options } = {}) {
  // For file uploads (FormData) the browser must set Content-Type itself,
  // including the multipart "boundary" that separates the form fields.
  const isForm = options.body instanceof FormData;
  const headers = { ...(isForm ? {} : { "Content-Type": "application/json" }), ...options.headers };
  const token = tokenStorage.get();
  if (auth && token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  } catch {
    // fetch() only throws on network failure (server down, CORS blocked, offline).
    throw new Error("Cannot reach the server. Is the backend running?");
  }

  if (response.status === 401 && auth) {
    tokenStorage.clear();
    onUnauthorized?.();
  }

  if (!response.ok) {
    throw new Error(await extractErrorMessage(response));
  }
  if (raw) return response; // caller reads the body itself (e.g. a PDF blob)
  if (response.status === 204) return null; // "No Content" (e.g. after DELETE)
  return response.json();
}

// FastAPI returns errors as {"detail": "..."} or, for validation errors,
// {"detail": [{"msg": "..."}, ...]}. Turn both into a readable string.
async function extractErrorMessage(response) {
  const fallback = `Request failed (HTTP ${response.status})`;
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d) => d.msg).join("; ");
  } catch {
    // Response body was not JSON.
  }
  return fallback;
}

// ---- API functions -----------------------------------------------------------

export const api = {
  // auth: false -> a 401 here means "wrong password", not "session expired".
  login: (email, password) =>
    request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
      auth: false,
    }),

  register: (fullName, email, password) =>
    request("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name: fullName, email, password }),
      auth: false,
    }),

  getCurrentUser: () => request("/api/auth/me"),

  sendMessage: (message, conversationId = null) =>
    request("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message, conversation_id: conversationId }),
    }),

  listConversations: () => request("/api/conversations"),

  getConversation: (conversationId) => request(`/api/conversations/${conversationId}`),

  // ---- HR documents (upload/list/delete: HR & admin only) ----

  listDocuments: () => request("/api/documents"),

  uploadDocument: (file, title) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return request("/api/documents", { method: "POST", body: form });
  },

  deleteDocument: (documentId) => request(`/api/documents/${documentId}`, { method: "DELETE" }),

  // The PDF endpoint needs our Authorization header, so a plain <a href> link
  // would not work. Instead we download it with fetch() and open it locally.
  openDocument: async (documentId, page) => {
    // Open the tab immediately (inside the click), or popup blockers stop it.
    const tab = window.open("", "_blank");
    try {
      const response = await request(`/api/documents/${documentId}/file`, { raw: true });
      const url = URL.createObjectURL(await response.blob());
      // "#page=N" makes the browser's PDF viewer jump to the cited page.
      tab.location.href = page ? `${url}#page=${page}` : url;
    } catch (err) {
      tab.close();
      throw err;
    }
  },
};
