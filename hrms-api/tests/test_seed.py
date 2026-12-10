from app.scripts.seed import COMPLETED_ONBOARDING_TASKS_FOR_NEW_JOINER, SAMPLE_EMPLOYEES, seed


def test_seed_creates_sample_data_once(client, capsys):
    seed()
    employees = client.get("/employees").json()
    assert len(employees) == len(SAMPLE_EMPLOYEES)
    assert all(e["email"].endswith("@nimbustech.example") for e in employees)

    priya = client.get("/employees", params={"q": "priya"}).json()[0]
    assert priya["manager_name"] == "Rahul Verma"
    leave = {b["leave_type"]: b for b in client.get(f"/employees/{priya['employee_code']}/leave").json()["balances"]}
    assert leave["casual"]["used_days"] == 5 and leave["casual"]["remaining_days"] == 3

    new_joiner = employees[-1]["employee_code"]
    onboarding = client.get(f"/employees/{new_joiner}/onboarding").json()
    assert onboarding["status"] == "in_progress"
    assert onboarding["completed_tasks"] == COMPLETED_ONBOARDING_TASKS_FOR_NEW_JOINER

    seed()  # running it again must not duplicate anything
    assert "skipping" in capsys.readouterr().out
    assert len(client.get("/employees").json()) == len(SAMPLE_EMPLOYEES)
