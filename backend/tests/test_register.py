import pytest

from app.core.config import get_settings

VALID = {"full_name": "Ravi Kumar", "email": "ravi@example.com", "password": "strong-pass-1"}


def register(client, **overrides):
    return client.post("/api/auth/register", json={**VALID, **overrides})


def test_register_creates_employee_and_logs_in(client):
    response = register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "ravi@example.com"
    assert body["user"]["role"] == "employee"

    # The returned token works immediately.
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.json()["full_name"] == "Ravi Kumar"


def test_registered_user_can_log_in_with_password(client):
    register(client)

    response = client.post(
        "/api/auth/login", json={"email": "ravi@example.com", "password": "strong-pass-1"}
    )
    assert response.status_code == 200


def test_client_cannot_choose_a_role(client):
    """A hacker editing the request in DevTools must not become admin."""
    response = client.post("/api/auth/register", json={**VALID, "role": "admin"})

    assert response.status_code == 201
    assert response.json()["user"]["role"] == "employee"


def test_duplicate_email_returns_409(client):
    register(client)

    response = register(client, email="RAVI@example.com")  # same email, different case
    assert response.status_code == 409


@pytest.mark.parametrize(
    "overrides",
    [
        {"password": "short"},
        {"password": "x" * 129},
        {"email": "not-an-email"},
        {"full_name": ""},
        {"full_name": "   "},
    ],
    ids=["short-password", "long-password", "bad-email", "empty-name", "blank-name"],
)
def test_invalid_registration_data_returns_422(client, overrides):
    assert register(client, **overrides).status_code == 422


def test_registration_can_be_disabled(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "allow_registration", False)

    response = register(client)
    assert response.status_code == 403
    assert "disabled" in response.json()["detail"]


def test_registration_limited_to_company_domains(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "allowed_email_domains", "mycompany.com, @mycompany.in")

    assert register(client, email="ravi@gmail.com").status_code == 422
    assert register(client, email="ravi@MyCompany.com").status_code == 201
    assert register(client, email="sita@mycompany.in").status_code == 201
