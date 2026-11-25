// The ONLY module that knows about URLs and fetch().
// Components and hooks call these functions instead of fetch() directly,
// so adding auth headers later (Phase 2) is a one-file change.

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers },
    });
  } catch {
    // fetch() only throws on network failure (server down, CORS blocked, offline).
    throw new Error("Cannot reach the server. Is the backend running?");
  }

  if (!response.ok) {
    throw new Error(await extractErrorMessage(response));
  }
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

export const api = {
  sendMessage: (message, conversationId = null) =>
    request("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message, conversation_id: conversationId }),
    }),

  listConversations: () => request("/api/conversations"),

  getConversation: (conversationId) => request(`/api/conversations/${conversationId}`),
};
