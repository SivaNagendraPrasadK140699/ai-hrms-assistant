from conftest import employee_payload


# --- create ---


def test_create_employee_generates_code_and_normalises_email(client):
    response = client.post(
        "/employees", json=employee_payload(email="  Ravi.Kumar@NimbusTech.example ")
    )

    assert response.status_code == 201
    body = response.json()
    assert body["employee_code"] == "EMP0001"
    assert body["full_name"] == "Ravi Kumar"
    assert body["email"] == "ravi.kumar@nimbustech.example"
    assert body["employment_type"] == "full_time"
    assert body["status"] == "active"
    assert body["manager_code"] is None


def test_codes_are_sequential(make_employee):
    first = make_employee()
    second = make_employee(email="second@nimbustech.example")
    assert (first["employee_code"], second["employee_code"]) == ("EMP0001", "EMP0002")


def test_duplicate_email_is_rejected_case_insensitively(client, make_employee):
    make_employee()
    response = client.post(
        "/employees", json=employee_payload(email="RAVI.KUMAR@nimbustech.example")
    )
    assert response.status_code == 409
    assert "already used by employee EMP0001" in response.json()["detail"]


def test_create_with_manager(client, make_employee):
    manager = make_employee(first_name="Rahul", last_name="Verma", email="rahul@nimbustech.example")
    body = client.post(
        "/employees", json=employee_payload(manager_code=manager["employee_code"].lower())
    ).json()
    assert body["manager_code"] == manager["employee_code"]
    assert body["manager_name"] == "Rahul Verma"


def test_unknown_manager_is_rejected(client):
    response = client.post("/employees", json=employee_payload(manager_code="EMP9999"))
    assert response.status_code == 422
    assert response.json()["detail"] == "Manager EMP9999 does not exist."


def test_inactive_manager_is_rejected(client, make_employee):
    manager = make_employee(email="old.manager@nimbustech.example")
    client.patch(f"/employees/{manager['employee_code']}", json={"status": "inactive"})
    response = client.post("/employees", json=employee_payload(manager_code="EMP0001"))
    assert response.status_code == 422
    assert "not an active employee" in response.json()["detail"]


def test_validation_errors(client):
    cases = [
        employee_payload(email="not-an-email"),
        employee_payload(first_name="   "),  # blank after stripping
        employee_payload(phone="abc"),
        employee_payload(date_of_joining="05/01/2026"),
        employee_payload(employment_type="freelancer"),
        employee_payload(departmnt="typo field"),  # unknown fields are rejected
    ]
    for payload in cases:
        assert client.post("/employees", json=payload).status_code == 422, payload

    missing = employee_payload()
    del missing["designation"]
    assert client.post("/employees", json=missing).status_code == 422


# --- get / search ---


def test_get_employee_by_code_is_case_insensitive(client, make_employee):
    make_employee()
    response = client.get("/employees/emp0001")
    assert response.status_code == 200
    assert response.json()["employee_code"] == "EMP0001"


def test_get_unknown_employee(client):
    response = client.get("/employees/EMP0404")
    assert response.status_code == 404
    assert response.json()["detail"] == "No employee found with code EMP0404."


def test_search(client, make_employee):
    make_employee()  # Ravi Kumar, Engineering
    make_employee(first_name="Priya", last_name="Nair", email="priya@nimbustech.example",
                  department="Finance")

    def codes(**params):
        return [e["employee_code"] for e in client.get("/employees", params=params).json()]

    assert codes() == ["EMP0001", "EMP0002"]
    assert codes(q="ravi kumar") == ["EMP0001"]  # full name
    assert codes(q="NAIR") == ["EMP0002"]  # case-insensitive, part of the name
    assert codes(q="priya@") == ["EMP0002"]  # email
    assert codes(q="emp0002") == ["EMP0002"]  # code
    assert codes(department="finance") == ["EMP0002"]
    assert codes(q="nobody") == []
    assert codes(limit=1) == ["EMP0001"]


def test_search_by_status(client, make_employee):
    make_employee()
    make_employee(email="leaver@nimbustech.example")
    client.patch("/employees/EMP0002", json={"status": "inactive"})
    assert [e["employee_code"] for e in client.get("/employees?status=inactive").json()] == [
        "EMP0002"
    ]


# --- update ---


def test_partial_update_changes_only_sent_fields(client, make_employee):
    original = make_employee(phone="+91 98765 43210")
    response = client.patch("/employees/EMP0001", json={"designation": "Senior Engineer"})

    assert response.status_code == 200
    body = response.json()
    assert body["designation"] == "Senior Engineer"
    assert body["phone"] == original["phone"]
    assert body["department"] == original["department"]


def test_update_can_clear_phone_and_manager(client, make_employee):
    make_employee(email="boss@nimbustech.example")
    make_employee(phone="+91 98765 43210", manager_code="EMP0001")
    body = client.patch("/employees/EMP0002", json={"phone": None, "manager_code": None}).json()
    assert body["phone"] is None and body["manager_code"] is None


def test_update_rejects_clearing_required_fields(client, make_employee):
    make_employee()
    response = client.patch("/employees/EMP0001", json={"first_name": None})
    assert response.status_code == 422
    assert "cannot be empty: first_name" in response.text


def test_empty_update_is_rejected(client, make_employee):
    make_employee()
    response = client.patch("/employees/EMP0001", json={})
    assert response.status_code == 422
    assert "at least one field" in response.text


def test_update_email_conflict(client, make_employee):
    make_employee()
    make_employee(email="other@nimbustech.example")
    response = client.patch("/employees/EMP0002", json={"email": "ravi.kumar@nimbustech.example"})
    assert response.status_code == 409


def test_update_keeping_own_email_is_fine(client, make_employee):
    make_employee()
    response = client.patch("/employees/EMP0001", json={"email": "RAVI.KUMAR@nimbustech.example"})
    assert response.status_code == 200


def test_employee_cannot_manage_themself(client, make_employee):
    make_employee()
    response = client.patch("/employees/EMP0001", json={"manager_code": "EMP0001"})
    assert response.status_code == 422
    assert response.json()["detail"] == "An employee cannot be their own manager."


def test_employee_code_cannot_be_changed(client, make_employee):
    make_employee()
    response = client.patch("/employees/EMP0001", json={"employee_code": "EMP0099"})
    assert response.status_code == 422


def test_update_unknown_employee(client):
    assert client.patch("/employees/EMP0404", json={"designation": "X"}).status_code == 404
