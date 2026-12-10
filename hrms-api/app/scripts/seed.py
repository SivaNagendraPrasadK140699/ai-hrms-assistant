"""Create the tables and add fictional sample data.

Run from the hrms-api/ folder:
    python -m app.scripts.seed            # create tables; add sample data if empty
    python -m app.scripts.seed --reset    # DELETE everything and start fresh

All people, emails (@nimbustech.example) and phone numbers are made up.
"""

import argparse
from datetime import date, timedelta

from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine
from app.models import Employee, LeaveType, TaskStatus
from app.schemas import EmployeeCreate
from app.services import employees, onboarding

DOMAIN = "nimbustech.example"  # .example is reserved: it can never be a real address

# (first, last, department, designation, manager_code, joined, {leave_type: used_days})
SAMPLE_EMPLOYEES = [
    ("Anita", "Sharma", "Human Resources", "HR Manager", None, date(2019, 4, 1),
     {LeaveType.ANNUAL: 6, LeaveType.CASUAL: 2, LeaveType.SICK: 1}),
    ("Rahul", "Verma", "Engineering", "Engineering Manager", None, date(2018, 7, 16),
     {LeaveType.ANNUAL: 10, LeaveType.CASUAL: 3}),
    ("Priya", "Nair", "Engineering", "Software Engineer", "EMP0002", date(2022, 1, 10),
     {LeaveType.ANNUAL: 4, LeaveType.CASUAL: 5, LeaveType.SICK: 3}),
    ("Arjun", "Reddy", "Engineering", "Senior Software Engineer", "EMP0002", date(2020, 9, 1),
     {LeaveType.ANNUAL: 12, LeaveType.SICK: 2}),
    ("Kavya", "Menon", "Finance", "Finance Manager", None, date(2021, 3, 15),
     {LeaveType.CASUAL: 1}),
    # A recent joiner whose onboarding is in progress.
    ("Meera", "Iyer", "Finance", "Finance Analyst", "EMP0005", date.today() - timedelta(days=10),
     {}),
]
COMPLETED_ONBOARDING_TASKS_FOR_NEW_JOINER = 3


def seed() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count(Employee.id))):
            print("Employees already exist; skipping sample data (use --reset to start fresh).")
            return

        for number, (first, last, dept, title, manager, joined, used) in enumerate(
            SAMPLE_EMPLOYEES, start=1
        ):
            # Going through the service applies the same rules as the API.
            employee = employees.create_employee(
                db,
                EmployeeCreate(
                    first_name=first,
                    last_name=last,
                    email=f"{first.lower()}.{last.lower()}@{DOMAIN}",
                    phone=f"+91 90000 {number:05d}",
                    department=dept,
                    designation=title,
                    manager_code=manager,
                    date_of_joining=joined,
                ),
            )
            for balance in employee.leave_balances:
                balance.used_days = used.get(balance.leave_type, 0)
            db.commit()
            print(f"  {employee.employee_code}  {employee.full_name:<14} {title}")

        new_joiner = employees.get_employee(db, f"EMP{len(SAMPLE_EMPLOYEES):04d}")
        onboarding.start_onboarding(db, new_joiner)
        for task in new_joiner.onboarding_tasks[:COMPLETED_ONBOARDING_TASKS_FOR_NEW_JOINER]:
            onboarding.update_task(db, new_joiner, task.id, TaskStatus.COMPLETED)
        print(f"Onboarding in progress for {new_joiner.employee_code} ({new_joiner.full_name}).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create tables and sample data for the mock HRMS.")
    parser.add_argument("--reset", action="store_true", help="drop all tables and data first")
    args = parser.parse_args()

    if args.reset:
        Base.metadata.drop_all(engine)
        print("Dropped all tables.")
    Base.metadata.create_all(engine)  # creates only the tables that don't exist yet
    print(f"Tables ready in {engine.url.render_as_string(hide_password=True)}")
    seed()


if __name__ == "__main__":
    main()
