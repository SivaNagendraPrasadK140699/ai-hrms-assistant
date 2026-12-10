"""Onboarding: a checklist of tasks per new employee.

"Starting onboarding" creates the standard checklist below (taken from
section 7 of the sample HR policy). The status is worked out from the tasks:
no tasks = not_started, some done = in_progress, all done = completed.
"""

import logging

from sqlalchemy.orm import Session

from app.errors import ConflictError, InvalidRequestError, NotFoundError
from app.models import Employee, EmployeeStatus, OnboardingTask, TaskStatus, utcnow

logger = logging.getLogger(__name__)

# (title, owner): who is responsible for completing the task.
STANDARD_CHECKLIST: list[tuple[str, str]] = [
    ("Submit PAN card and Aadhaar card copies", "Employee"),
    ("Submit educational certificates", "Employee"),
    ("Submit relieving letter and last 3 months' payslips", "Employee"),
    ("Submit photographs and a cancelled cheque", "Employee"),
    ("Issue laptop, ID card and HRMS portal access", "IT"),
    ("Attend the 2-hour HR induction session", "HR"),
    ("Assign an onboarding buddy for the first 30 days", "Manager"),
]


def start_onboarding(db: Session, employee: Employee) -> Employee:
    if employee.status != EmployeeStatus.ACTIVE:
        raise InvalidRequestError(
            f"Employee {employee.employee_code} is inactive; onboarding cannot be started."
        )
    if employee.onboarding_tasks:
        raise ConflictError(f"Onboarding has already been started for {employee.employee_code}.")

    employee.onboarding_tasks = [
        OnboardingTask(sort_order=i, title=title, owner=owner)
        for i, (title, owner) in enumerate(STANDARD_CHECKLIST, start=1)
    ]
    db.commit()
    logger.info("Started onboarding for %s", employee.employee_code)
    return employee


def update_task(db: Session, employee: Employee, task_id: int, status: TaskStatus) -> Employee:
    task = next((t for t in employee.onboarding_tasks if t.id == task_id), None)
    if task is None:
        # Also covers a task id that belongs to a different employee.
        raise NotFoundError(f"Employee {employee.employee_code} has no onboarding task {task_id}.")
    task.status = status
    task.completed_at = utcnow() if status == TaskStatus.COMPLETED else None
    db.commit()
    return employee
