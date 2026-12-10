"""Business errors raised by the services.

Services don't know about HTTP; main.py turns these into JSON responses
({"detail": "..."}) with the matching status code. The messages are written
to be readable by people AND by an AI agent, because the MCP server passes
them on to the LLM.
"""


class HRMSError(Exception):
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(HRMSError):
    status_code = 404


class ConflictError(HRMSError):
    status_code = 409


class InvalidRequestError(HRMSError):
    status_code = 422
