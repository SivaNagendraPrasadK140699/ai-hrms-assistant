"""HTTP client for the HRMS REST API.

This is the only file that knows HRMS URLs, the API key header and HTTP
status codes. The tools call plain Python methods; if a real HRMS with a
different API replaced the mock, mostly this file would change.

Every failure becomes an HRMSError whose message is safe and useful to show
the AI (and through it, the user). Because HRMSError is an MCP ToolError,
the SDK sends that message back as the tool result. Any OTHER exception is
reported only as "Error executing tool", so internal details never leak.
"""

import logging
from typing import Any
from urllib.parse import quote

import httpx2
from mcp.server.mcpserver.exceptions import ToolError

logger = logging.getLogger(__name__)


class HRMSError(ToolError):
    """A failure the AI should see and can explain or act on."""


class HRMSClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout_seconds: float = 10,
        transport: httpx2.BaseTransport | None = None,  # tests pass a fake transport
    ):
        # One Client reuses connections across calls (faster than a new one each time).
        self._http = httpx2.Client(
            base_url=base_url,
            headers={"X-API-Key": api_key},
            timeout=timeout_seconds,
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    # --- employees ---

    def search_employees(
        self, query: str | None, department: str | None, status: str | None, limit: int
    ) -> list[dict]:
        params = {"q": query, "department": department, "status": status, "limit": limit}
        return self._request("GET", "/employees", params=_without_none(params))

    def get_employee(self, employee_code: str) -> dict:
        return self._request("GET", _employee_path(employee_code))

    def create_employee(self, data: dict[str, Any]) -> dict:
        return self._request("POST", "/employees", json=data)

    def update_employee(self, employee_code: str, changes: dict[str, Any]) -> dict:
        return self._request("PATCH", _employee_path(employee_code), json=changes)

    # --- onboarding ---

    def start_onboarding(self, employee_code: str) -> dict:
        return self._request("POST", _employee_path(employee_code, "onboarding"))

    def get_onboarding_status(self, employee_code: str) -> dict:
        return self._request("GET", _employee_path(employee_code, "onboarding"))

    # --- leave ---

    def get_leave_balances(self, employee_code: str, year: int | None) -> dict:
        params = _without_none({"year": year})
        return self._request("GET", _employee_path(employee_code, "leave"), params=params)

    # --- plumbing ---

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx2.TimeoutException:
            logger.warning("HRMS timed out: %s %s", method, path)
            raise HRMSError("The HRMS system did not respond in time. Please try again later.")
        except httpx2.TransportError as exc:  # connection refused, DNS failure, ...
            logger.error("HRMS unreachable: %s %s (%s)", method, path, exc)
            raise HRMSError("The HRMS system is unreachable right now. Please try again later.")

        if response.status_code == 401:
            # Our own configuration is wrong. Log it for the admin; never echo the key.
            logger.error("HRMS rejected the API key; check HRMS_API_KEY in mcp-server/.env")
            raise HRMSError(
                "The assistant is not authorised to use the HRMS (configuration problem). "
                "Please contact the administrator."
            )
        if response.status_code >= 500:
            logger.error("HRMS error %s on %s %s", response.status_code, method, path)
            raise HRMSError("The HRMS system had an internal error. Please try again later.")
        if response.status_code >= 400:
            # 404 / 409 / 422: the HRMS explains what is wrong; pass that on.
            raise HRMSError(_error_detail(response))
        return response.json()


def _employee_path(employee_code: str, *parts: str) -> str:
    # quote(..., safe="") turns "/" into %2F, so a code can never change the URL path
    # (for example "EMP0001/../other"). The tools also validate the format.
    return "/".join(["/employees", quote(employee_code, safe=""), *parts])


def _without_none(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if value is not None}


def _error_detail(response: httpx2.Response) -> str:
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list):
        # FastAPI validation errors: [{"loc": ["body", "email"], "msg": "..."}, ...]
        problems = [
            f"{'.'.join(str(p) for p in item.get('loc', [])[1:]) or 'request'}: {item.get('msg')}"
            for item in detail
            if isinstance(item, dict)
        ]
        return "Invalid input. " + "; ".join(problems)
    return f"The HRMS rejected the request (HTTP {response.status_code})."
