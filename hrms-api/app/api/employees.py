"""REST endpoints of the mock HRMS. Every route requires the X-API-Key header.

Routes are thin: they parse input, call a service, and shape the output.
Business errors (not found, duplicate email, ...) are raised by the services
and converted to JSON by the handler in main.py.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import EmployeeStatus
from app.schemas import (
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
    LeaveSummaryOut,
    OnboardingStatusOut,
    TaskUpdate,
)
from app.security import require_api_key
from app.services import employees, leave, onboarding

router = APIRouter(
    prefix="/employees", tags=["employees"], dependencies=[Depends(require_api_key)]
)


@router.get("", response_model=list[EmployeeOut])
def search_employees(
    q: str | None = Query(default=None, max_length=100, description="Name, email or code"),
    department: str | None = Query(default=None, max_length=80),
    status: EmployeeStatus | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    found = employees.search_employees(db, q, department, status, limit)
    return [EmployeeOut.from_model(e) for e in found]


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(data: EmployeeCreate, db: Session = Depends(get_db)):
    return EmployeeOut.from_model(employees.create_employee(db, data))


@router.get("/{employee_code}", response_model=EmployeeOut)
def get_employee(employee_code: str, db: Session = Depends(get_db)):
    return EmployeeOut.from_model(employees.get_employee(db, employee_code))


@router.patch("/{employee_code}", response_model=EmployeeOut)
def update_employee(employee_code: str, data: EmployeeUpdate, db: Session = Depends(get_db)):
    return EmployeeOut.from_model(employees.update_employee(db, employee_code, data))


@router.post(
    "/{employee_code}/onboarding",
    response_model=OnboardingStatusOut,
    status_code=status.HTTP_201_CREATED,
)
def start_onboarding(employee_code: str, db: Session = Depends(get_db)):
    employee = employees.get_employee(db, employee_code)
    return OnboardingStatusOut.from_model(onboarding.start_onboarding(db, employee))


@router.get("/{employee_code}/onboarding", response_model=OnboardingStatusOut)
def get_onboarding_status(employee_code: str, db: Session = Depends(get_db)):
    return OnboardingStatusOut.from_model(employees.get_employee(db, employee_code))


@router.patch(
    "/{employee_code}/onboarding/tasks/{task_id}", response_model=OnboardingStatusOut
)
def update_onboarding_task(
    employee_code: str, task_id: int, data: TaskUpdate, db: Session = Depends(get_db)
):
    employee = employees.get_employee(db, employee_code)
    return OnboardingStatusOut.from_model(
        onboarding.update_task(db, employee, task_id, data.status)
    )


@router.get("/{employee_code}/leave", response_model=LeaveSummaryOut)
def get_leave_balances(
    employee_code: str,
    year: int | None = Query(default=None, ge=2000, le=2100),
    db: Session = Depends(get_db),
):
    employee = employees.get_employee(db, employee_code)
    year, rows = leave.get_leave_balances(db, employee, year)
    return LeaveSummaryOut.from_model(employee, year, rows)
