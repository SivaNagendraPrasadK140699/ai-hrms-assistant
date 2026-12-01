"""Base error for failures of external AI services (LLM, embeddings).

Each subclass carries the HTTP status to return and a message that is safe to
show users. Technical details are logged where the error is raised.
"""


class AIServiceError(Exception):
    status_code = 503
    user_message = "The AI assistant is unavailable right now. Please try again shortly."
