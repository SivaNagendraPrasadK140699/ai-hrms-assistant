"""Each tool tested through a real MCP client session, like an agent would use it."""

import pytest
from conftest import EMPLOYEE

pytestmark = pytest.mark.anyio

EXPECTED_TOOLS = {
    "search_employees",
    "get_employee",
    "create_employee",
    "update_employee",
    "start_onboarding",
    "get_onboarding_status",
    "get_employee_leave",
}
READ_ONLY_TOOLS = {"search_employees", "get_employee", "get_onboarding_status", "get_employee_leave"}

NEW_EMPLOYEE = {
    "first_name": "Ravi",
    "last_name": "Kumar",
    "email": "ravi.kumar@nimbustech.example",
    "department": "Engineering",
    "designation": "Software Engineer",
    "date_of_joining": "2026-12-15",
}


def error_text(result) -> str:
    assert result.is_error, "expected the tool call to fail"
    return result.content[0].text


# --- discovery ---


async def test_lists_all_tools_with_descriptions_and_hints(mcp_client):
    tools = {t.name: t for t in (await mcp_client.list_tools()).tools}

    assert set(tools) == EXPECTED_TOOLS
    for name, tool in tools.items():
        assert tool.description, name
        assert tool.annotations.read_only_hint is (name in READ_ONLY_TOOLS), name


async def test_create_employee_schema_marks_required_fields(mcp_client):
    tools = {t.name: t for t in (await mcp_client.list_tools()).tools}
    schema = tools["create_employee"].input_schema

    assert set(schema["required"]) == set(NEW_EMPLOYEE)
    assert schema["properties"]["date_of_joining"]["format"] == "date"
    assert "Work email" in schema["properties"]["email"]["description"]


# --- get / search ---


async def test_get_employee_normalises_the_code(mcp_client, fake_hrms):
    result = await mcp_client.call_tool("get_employee", {"employee_code": " emp0003 "})

    assert not result.is_error
    assert fake_hrms.last.method == "GET"
    assert fake_hrms.last.url.path == "/employees/EMP0003"
    assert "Priya Nair" in result.content[0].text


async def test_invalid_code_is_rejected_before_calling_the_hrms(mcp_client, fake_hrms):
    result = await mcp_client.call_tool("get_employee", {"employee_code": "Priya"})

    assert "use search_employees first" in error_text(result)
    assert fake_hrms.requests == []


async def test_search_returns_a_compact_summary(mcp_client, fake_hrms):
    fake_hrms.reply(200, [EMPLOYEE])
    result = await mcp_client.call_tool("search_employees", {"query": "priya"})

    assert not result.is_error
    assert dict(fake_hrms.last.url.params) == {"q": "priya", "limit": "10"}
    text = result.content[0].text
    assert '"count": 1' in text and "EMP0003" in text
    assert "phone" not in text  # details are left for get_employee


# --- create ---


async def test_create_employee_sends_the_details(mcp_client, fake_hrms):
    fake_hrms.reply(201, {**EMPLOYEE, "employee_code": "EMP0008"})
    result = await mcp_client.call_tool(
        "create_employee", {**NEW_EMPLOYEE, "manager_code": "emp0002"}
    )

    assert not result.is_error
    assert (fake_hrms.last.method, fake_hrms.last.url.path) == ("POST", "/employees")
    assert fake_hrms.last_json() == {
        **NEW_EMPLOYEE,
        "manager_code": "EMP0002",
        "employment_type": "full_time",
    }  # no "phone" key: it was not given


@pytest.mark.parametrize(
    "bad_arguments",
    [
        {k: v for k, v in NEW_EMPLOYEE.items() if k != "email"},  # missing a required field
        {**NEW_EMPLOYEE, "date_of_joining": "15/12/2026"},  # wrong date format
        {**NEW_EMPLOYEE, "employment_type": "freelancer"},  # not an allowed value
        {**NEW_EMPLOYEE, "manager_code": "Rahul"},  # not a code
    ],
)
async def test_create_employee_rejects_bad_arguments(mcp_client, fake_hrms, bad_arguments):
    result = await mcp_client.call_tool("create_employee", bad_arguments)
    assert result.is_error
    assert fake_hrms.requests == []


async def test_hrms_business_errors_reach_the_agent(mcp_client, fake_hrms):
    fake_hrms.reply(409, {"detail": "The email ravi.kumar@nimbustech.example is already used by employee EMP0007."})
    result = await mcp_client.call_tool("create_employee", NEW_EMPLOYEE)
    assert "already used by employee EMP0007" in error_text(result)


async def test_unexpected_errors_are_hidden_from_the_agent(mcp_client, fake_hrms):
    # A 200 response that isn't JSON makes the client fail in an unexpected way.
    fake_hrms.reply(200, text="<html>internal proxy page with secrets</html>")
    result = await mcp_client.call_tool("get_employee", {"employee_code": "EMP0003"})
    assert "secrets" not in error_text(result)


# --- update ---


async def test_update_sends_only_the_given_fields(mcp_client, fake_hrms):
    result = await mcp_client.call_tool(
        "update_employee", {"employee_code": "EMP0003", "designation": "Senior Engineer"}
    )

    assert not result.is_error
    assert (fake_hrms.last.method, fake_hrms.last.url.path) == ("PATCH", "/employees/EMP0003")
    assert fake_hrms.last_json() == {"designation": "Senior Engineer"}


async def test_update_can_clear_fields(mcp_client, fake_hrms):
    await mcp_client.call_tool(
        "update_employee", {"employee_code": "EMP0003", "clear_fields": ["phone", "manager_code"]}
    )
    assert fake_hrms.last_json() == {"phone": None, "manager_code": None}


async def test_update_rejects_set_and_clear_of_the_same_field(mcp_client, fake_hrms):
    result = await mcp_client.call_tool(
        "update_employee",
        {"employee_code": "EMP0003", "phone": "+91 90000 11111", "clear_fields": ["phone"]},
    )
    assert "Cannot both set and clear: phone" in error_text(result)
    assert fake_hrms.requests == []


async def test_update_with_nothing_to_change(mcp_client, fake_hrms):
    result = await mcp_client.call_tool("update_employee", {"employee_code": "EMP0003"})
    assert "Nothing to update" in error_text(result)
    assert fake_hrms.requests == []


# --- onboarding and leave ---


async def test_start_onboarding(mcp_client, fake_hrms):
    fake_hrms.reply(201, {"employee_code": "EMP0003", "status": "in_progress", "tasks": []})
    result = await mcp_client.call_tool("start_onboarding", {"employee_code": "EMP0003"})

    assert not result.is_error
    assert (fake_hrms.last.method, fake_hrms.last.url.path) == (
        "POST",
        "/employees/EMP0003/onboarding",
    )


async def test_get_onboarding_status(mcp_client, fake_hrms):
    fake_hrms.reply(200, {"employee_code": "EMP0003", "status": "not_started", "tasks": []})
    result = await mcp_client.call_tool("get_onboarding_status", {"employee_code": "EMP0003"})

    assert (fake_hrms.last.method, fake_hrms.last.url.path) == (
        "GET",
        "/employees/EMP0003/onboarding",
    )
    assert "not_started" in result.content[0].text


async def test_get_employee_leave_with_and_without_year(mcp_client, fake_hrms):
    fake_hrms.reply(200, {"employee_code": "EMP0003", "year": 2025, "balances": []})

    await mcp_client.call_tool("get_employee_leave", {"employee_code": "EMP0003"})
    assert fake_hrms.last.url.path == "/employees/EMP0003/leave"
    assert dict(fake_hrms.last.url.params) == {}

    await mcp_client.call_tool("get_employee_leave", {"employee_code": "EMP0003", "year": 2025})
    assert dict(fake_hrms.last.url.params) == {"year": "2025"}

    result = await mcp_client.call_tool("get_employee_leave", {"employee_code": "EMP0003", "year": 1999})
    assert result.is_error
