from datetime import date

from app.services.onboarding import STANDARD_CHECKLIST


# --- onboarding ---


def test_onboarding_not_started_by_default(client, make_employee):
    make_employee()
    body = client.get("/employees/EMP0001/onboarding").json()
    assert body["status"] == "not_started"
    assert body["tasks"] == [] and body["progress_percent"] == 0


def test_start_onboarding_creates_the_standard_checklist(client, make_employee):
    make_employee()
    response = client.post("/employees/EMP0001/onboarding")

    assert response.status_code == 201
    body = response.json()
    assert body["employee_name"] == "Ravi Kumar"
    assert body["status"] == "in_progress"
    assert body["total_tasks"] == len(STANDARD_CHECKLIST)
    assert [t["title"] for t in body["tasks"]] == [title for title, _ in STANDARD_CHECKLIST]
    assert all(t["status"] == "pending" for t in body["tasks"])


def test_onboarding_cannot_start_twice(client, make_employee):
    make_employee()
    client.post("/employees/EMP0001/onboarding")
    response = client.post("/employees/EMP0001/onboarding")
    assert response.status_code == 409
    assert "already been started" in response.json()["detail"]


def test_onboarding_cannot_start_for_inactive_employee(client, make_employee):
    make_employee()
    client.patch("/employees/EMP0001", json={"status": "inactive"})
    assert client.post("/employees/EMP0001/onboarding").status_code == 422


def test_completing_tasks_updates_progress(client, make_employee):
    make_employee()
    tasks = client.post("/employees/EMP0001/onboarding").json()["tasks"]

    body = client.patch(
        f"/employees/EMP0001/onboarding/tasks/{tasks[0]['id']}", json={"status": "completed"}
    ).json()
    assert body["completed_tasks"] == 1
    assert body["progress_percent"] == round(100 / len(tasks))
    assert body["tasks"][0]["completed_at"] is not None

    for task in tasks[1:]:
        client.patch(f"/employees/EMP0001/onboarding/tasks/{task['id']}", json={"status": "completed"})
    body = client.get("/employees/EMP0001/onboarding").json()
    assert body["status"] == "completed" and body["progress_percent"] == 100

    # Reopening a task clears its completion time.
    body = client.patch(
        f"/employees/EMP0001/onboarding/tasks/{tasks[0]['id']}", json={"status": "pending"}
    ).json()
    assert body["status"] == "in_progress"
    assert body["tasks"][0]["completed_at"] is None


def test_cannot_update_another_employees_task(client, make_employee):
    make_employee()
    make_employee(email="other@nimbustech.example")
    other_task = client.post("/employees/EMP0002/onboarding").json()["tasks"][0]
    client.post("/employees/EMP0001/onboarding")

    response = client.patch(
        f"/employees/EMP0001/onboarding/tasks/{other_task['id']}", json={"status": "completed"}
    )
    assert response.status_code == 404


def test_onboarding_unknown_employee(client):
    assert client.get("/employees/EMP0404/onboarding").status_code == 404
    assert client.post("/employees/EMP0404/onboarding").status_code == 404


# --- leave ---


def test_new_employee_gets_policy_leave_entitlement(client, make_employee):
    make_employee()
    body = client.get("/employees/EMP0001/leave").json()

    assert body["year"] == date.today().year
    assert {b["leave_type"]: b["entitled_days"] for b in body["balances"]} == {
        "annual": 18,
        "casual": 8,
        "sick": 10,
    }
    assert all(b["remaining_days"] == b["entitled_days"] for b in body["balances"])


def test_leave_for_a_year_without_records_is_empty(client, make_employee):
    make_employee()
    body = client.get("/employees/EMP0001/leave", params={"year": 2001}).json()
    assert body["year"] == 2001 and body["balances"] == []


def test_leave_unknown_employee(client):
    assert client.get("/employees/EMP0404/leave").status_code == 404
