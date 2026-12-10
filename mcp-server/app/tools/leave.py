"""Leave tools."""

from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from app.hrms_client import HRMSClient
from app.tools.common import EmployeeCode, check_code


def register_leave_tools(server: MCPServer, hrms: HRMSClient) -> None:
    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def get_employee_leave(
        employee_code: EmployeeCode,
        year: Annotated[
            int | None, Field(ge=2000, le=2100, description="Defaults to the current year.")
        ] = None,
    ) -> dict[str, Any]:
        """Get an employee's leave balances (annual, casual, sick) for a year:
        days entitled, used and remaining.

        For leave RULES (how many days the policy allows, how to apply), the
        HR policy documents are the source, not this tool.
        """
        return hrms.get_leave_balances(check_code(employee_code), year)
