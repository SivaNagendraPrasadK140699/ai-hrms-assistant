"""Test helpers.

FakeHRMS answers HTTP requests in memory (httpx2.MockTransport), so the REAL
HRMSClient and the REAL MCP server are tested without a running HRMS API.
`mcp_client` connects to the server in memory, the same way an agent would
over HTTP: list_tools, call_tool, ...
"""

import json

import httpx2
import pytest
from mcp import Client

from app.hrms_client import HRMSClient
from app.server import create_server

API_KEY = "test-api-key-that-is-at-least-32-characters"

EMPLOYEE = {
    "employee_code": "EMP0003",
    "first_name": "Priya",
    "last_name": "Nair",
    "full_name": "Priya Nair",
    "email": "priya.nair@nimbustech.example",
    "phone": "+91 90000 00003",
    "department": "Engineering",
    "designation": "Software Engineer",
    "manager_code": "EMP0002",
    "manager_name": "Rahul Verma",
    "date_of_joining": "2022-01-10",
    "employment_type": "full_time",
    "status": "active",
    "created_at": "2026-12-10T09:00:00Z",
    "updated_at": "2026-12-10T09:00:00Z",
}


class FakeHRMS:
    """Records every request; replies with whatever a test configured.

    fake.reply(200, {...})            -> the next requests get this response
    fake.reply(raise_=SomeError(...)) -> simulate a network failure
    """

    def __init__(self):
        self.requests: list[httpx2.Request] = []
        self.reply(200, EMPLOYEE)

    def reply(self, status=200, body=None, *, raise_=None, text=None):
        self._status, self._body, self._raise, self._text = status, body, raise_, text

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self._raise:
            raise self._raise
        if self._text is not None:
            return httpx2.Response(self._status, text=self._text)
        return httpx2.Response(self._status, json=self._body)

    @property
    def last(self) -> httpx2.Request:
        return self.requests[-1]

    def last_json(self) -> dict:
        return json.loads(self.last.content)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def fake_hrms():
    return FakeHRMS()


@pytest.fixture
def hrms_client(fake_hrms):
    client = HRMSClient(
        "http://hrms.test", API_KEY, transport=httpx2.MockTransport(fake_hrms.handle)
    )
    yield client
    client.close()


@pytest.fixture
def server(hrms_client):
    return create_server(hrms_client)


@pytest.fixture
async def mcp_client(server):
    async with Client(server) as client:
        yield client
