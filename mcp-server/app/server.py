"""HRMS MCP server: exposes HRMS operations as tools an AI agent can call.

    AI agent (Phase 5) --MCP--> this server --HTTP + X-API-Key--> HRMS API

Run (from the mcp-server/ folder):  python -m app.server
MCP endpoint: http://127.0.0.1:8100/mcp     Health: http://127.0.0.1:8100/health

The server holds no data and no business rules of its own: it describes
operations in a way an LLM understands, validates the arguments, and
forwards them to the HRMS, which stays the system of record.
"""

import logging

import anyio
from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import get_settings
from app.hrms_client import HRMSClient, HRMSError
from app.tools.employee import register_employee_tools
from app.tools.leave import register_leave_tools
from app.tools.onboarding import register_onboarding_tools

logger = logging.getLogger(__name__)

INSTRUCTIONS = """\
Tools for the company HRMS: employee records, onboarding and leave balances.
Employees are identified by codes like EMP0001; if you only know a name,
call search_employees first. Ask the user to confirm before calling any tool
that creates or changes data (create_employee, update_employee, start_onboarding).
"""


def create_server(hrms: HRMSClient) -> MCPServer:
    """Build the server around an HRMS client (tests pass a fake one)."""
    server = MCPServer(name="hrms-mcp-server", version="0.1.0", instructions=INSTRUCTIONS)

    register_employee_tools(server, hrms)
    register_onboarding_tools(server, hrms)
    register_leave_tools(server, hrms)

    @server.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> JSONResponse:
        # A plain HTTP route next to /mcp, for people and Docker health checks.
        # It also tells you whether the HRMS behind this server is reachable.
        try:
            # The HRMS client is blocking; run it in a worker thread so the
            # server's event loop keeps serving other requests meanwhile.
            await anyio.to_thread.run_sync(
                lambda: hrms.search_employees(query=None, department=None, status=None, limit=1)
            )
            hrms_status = "ok"
        except HRMSError as exc:
            hrms_status = str(exc)
        return JSONResponse({"status": "ok", "hrms": hrms_status})

    return server


def main() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    hrms = HRMSClient(
        base_url=settings.hrms_api_url,
        api_key=settings.hrms_api_key.get_secret_value(),
        timeout_seconds=settings.hrms_timeout_seconds,
    )
    server = create_server(hrms)
    logger.info(
        "MCP endpoint: http://%s:%s/mcp (HRMS: %s)",
        settings.mcp_host, settings.mcp_port, settings.hrms_api_url,
    )
    try:
        # Streamable HTTP: the agent connects over the network, so the MCP
        # server can run as its own process / container (Phase 7).
        server.run("streamable-http", host=settings.mcp_host, port=settings.mcp_port)
    finally:
        hrms.close()


if __name__ == "__main__":
    main()
