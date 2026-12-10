"""Onboarding tools: start onboarding and check its progress."""

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app.hrms_client import HRMSClient
from app.tools.common import EmployeeCode, check_code


def register_onboarding_tools(server: MCPServer, hrms: HRMSClient) -> None:
    @server.tool(
        annotations=ToolAnnotations(
            read_only_hint=False, destructive_hint=False, idempotent_hint=False
        )
    )
    def start_onboarding(employee_code: EmployeeCode) -> dict[str, Any]:
        """Start onboarding for an employee, usually right after creating them.

        Creates the standard onboarding checklist (documents, laptop and ID card,
        HR induction, buddy assignment). Fails if onboarding was already started.
        Confirm with the user before calling this.
        """
        return hrms.start_onboarding(check_code(employee_code))

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def get_onboarding_status(employee_code: EmployeeCode) -> dict[str, Any]:
        """Get an employee's onboarding progress: overall status (not_started,
        in_progress or completed), percentage done, and each checklist task
        with its owner and whether it is pending or completed."""
        return hrms.get_onboarding_status(check_code(employee_code))
