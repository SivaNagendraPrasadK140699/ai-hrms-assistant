import httpx2
import pytest
from conftest import API_KEY

from app.hrms_client import HRMSError


def test_sends_api_key_and_returns_json(hrms_client, fake_hrms):
    employee = hrms_client.get_employee("EMP0003")

    assert employee["full_name"] == "Priya Nair"
    assert fake_hrms.last.headers["X-API-Key"] == API_KEY
    assert str(fake_hrms.last.url) == "http://hrms.test/employees/EMP0003"


def test_search_leaves_out_empty_filters(hrms_client, fake_hrms):
    fake_hrms.reply(200, [])
    hrms_client.search_employees(query="priya", department=None, status=None, limit=5)
    assert dict(fake_hrms.last.url.params) == {"q": "priya", "limit": "5"}


def test_employee_code_cannot_change_the_url_path(hrms_client, fake_hrms):
    hrms_client.get_employee("EMP0001/../../admin")
    assert fake_hrms.last.url.raw_path == b"/employees/EMP0001%2F..%2F..%2Fadmin"


def test_business_errors_pass_the_hrms_message_on(hrms_client, fake_hrms):
    fake_hrms.reply(409, {"detail": "The email x@y.example is already used by employee EMP0007."})
    with pytest.raises(HRMSError, match="already used by employee EMP0007"):
        hrms_client.create_employee({})


def test_validation_errors_are_summarised(hrms_client, fake_hrms):
    fake_hrms.reply(
        422,
        {
            "detail": [
                {"loc": ["body", "email"], "msg": "Value error, must be a valid email address"},
                {"loc": ["body", "designation"], "msg": "Field required"},
            ]
        },
    )
    with pytest.raises(HRMSError) as error:
        hrms_client.create_employee({})
    assert str(error.value) == (
        "Invalid input. email: Value error, must be a valid email address; "
        "designation: Field required"
    )


def test_wrong_api_key_gives_a_safe_message(hrms_client, fake_hrms):
    fake_hrms.reply(401, {"detail": "Missing or invalid API key."})
    with pytest.raises(HRMSError, match="not authorised") as error:
        hrms_client.get_employee("EMP0001")
    assert API_KEY not in str(error.value)


def test_server_errors_are_generic(hrms_client, fake_hrms):
    fake_hrms.reply(500, text="Traceback ... psycopg.OperationalError ... password=secret")
    with pytest.raises(HRMSError) as error:
        hrms_client.get_employee("EMP0001")
    assert str(error.value) == "The HRMS system had an internal error. Please try again later."


@pytest.mark.parametrize(
    "failure, message",
    [
        (httpx2.ReadTimeout("slow"), "did not respond in time"),
        (httpx2.ConnectError("refused"), "unreachable"),
    ],
)
def test_network_failures(hrms_client, fake_hrms, failure, message):
    fake_hrms.reply(raise_=failure)
    with pytest.raises(HRMSError, match=message):
        hrms_client.get_employee("EMP0001")
