from conftest import API_KEY


def test_health_needs_no_key(anonymous_client):
    response = anonymous_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_employee_routes_reject_missing_key(anonymous_client):
    response = anonymous_client.get("/employees")
    assert response.status_code == 401
    assert response.json()["detail"] == "Missing or invalid API key."


def test_employee_routes_reject_wrong_key(anonymous_client):
    wrong = API_KEY[:-1] + "x"
    response = anonymous_client.get("/employees", headers={"X-API-Key": wrong})
    assert response.status_code == 401


def test_every_employee_route_is_protected(anonymous_client):
    calls = [
        ("get", "/employees/EMP0001"),
        ("post", "/employees"),
        ("patch", "/employees/EMP0001"),
        ("post", "/employees/EMP0001/onboarding"),
        ("get", "/employees/EMP0001/onboarding"),
        ("patch", "/employees/EMP0001/onboarding/tasks/1"),
        ("get", "/employees/EMP0001/leave"),
    ]
    for method, url in calls:
        response = getattr(anonymous_client, method)(url)
        assert response.status_code == 401, (method, url)
