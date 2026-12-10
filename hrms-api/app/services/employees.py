"""Employee business rules: lookup, search, create and update.

Rules enforced here (not in the MCP server, not in the AI): an HRMS must
protect its own data no matter who calls it.
- Emails are unique (case-insensitive; stored lowercase).
- Employee codes (EMP0001, EMP0002, ...) are generated here, never chosen by the caller.
- A manager must be an existing, active employee, and cannot be the employee themself.
- Employees are never deleted; leaving the company sets status "inactive".
"""

import logging
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, InvalidRequestError, NotFoundError
from app.models import Employee, EmployeeStatus, LeaveBalance
from app.schemas import EmployeeCreate, EmployeeUpdate
from app.services.leave import LEAVE_ENTITLEMENTS

logger = logging.getLogger(__name__)

CODE_PREFIX = "EMP"


def normalize_code(code: str) -> str:
    return code.strip().upper()


def get_employee(db: Session, employee_code: str) -> Employee:
    code = normalize_code(employee_code)
    employee = db.scalar(select(Employee).where(Employee.employee_code == code))
    if employee is None:
        raise NotFoundError(f"No employee found with code {code}.")
    return employee


def search_employees(
    db: Session,
    query: str | None = None,
    department: str | None = None,
    status: EmployeeStatus | None = None,
    limit: int = 20,
) -> list[Employee]:
    """Case-insensitive search by name, email or code, with optional filters."""
    stmt = select(Employee)
    if query and query.strip():
        pattern = f"%{query.strip().lower()}%"
        full_name = func.lower(Employee.first_name + " " + Employee.last_name)
        stmt = stmt.where(
            or_(
                full_name.like(pattern),
                func.lower(Employee.email).like(pattern),
                func.lower(Employee.employee_code).like(pattern),
            )
        )
    if department and department.strip():
        stmt = stmt.where(func.lower(Employee.department) == department.strip().lower())
    if status is not None:
        stmt = stmt.where(Employee.status == status)
    return list(db.scalars(stmt.order_by(Employee.employee_code).limit(limit)))


def create_employee(db: Session, data: EmployeeCreate) -> Employee:
    _ensure_email_free(db, data.email)
    employee = Employee(
        employee_code=_next_employee_code(db),
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email,
        phone=data.phone,
        department=data.department,
        designation=data.designation,
        manager=_resolve_manager(db, data.manager_code),
        date_of_joining=data.date_of_joining,
        employment_type=data.employment_type,
    )
    # Every new employee starts with this year's leave entitlement (policy section 3).
    year = date.today().year
    employee.leave_balances = [
        LeaveBalance(leave_type=leave_type, year=year, entitled_days=days, used_days=0)
        for leave_type, days in LEAVE_ENTITLEMENTS.items()
    ]
    db.add(employee)
    _commit(db, "Another employee was created at the same moment; please try again.")
    logger.info("Created employee %s", employee.employee_code)
    return employee


def update_employee(db: Session, employee_code: str, data: EmployeeUpdate) -> Employee:
    employee = get_employee(db, employee_code)
    changes = data.model_dump(exclude_unset=True)  # only the fields the caller sent

    if "email" in changes and changes["email"] != employee.email:
        _ensure_email_free(db, changes["email"])
    if "manager_code" in changes:
        manager = _resolve_manager(db, changes.pop("manager_code"))
        if manager is not None and manager.id == employee.id:
            raise InvalidRequestError("An employee cannot be their own manager.")
        employee.manager = manager

    for field, value in changes.items():
        setattr(employee, field, value)
    _commit(db, "That email address is already used by another employee.")
    logger.info("Updated employee %s: %s", employee.employee_code, sorted(data.model_fields_set))
    return employee


def _ensure_email_free(db: Session, email: str) -> None:
    taken_by = db.scalar(select(Employee.employee_code).where(Employee.email == email))
    if taken_by:
        raise ConflictError(f"The email {email} is already used by employee {taken_by}.")


def _resolve_manager(db: Session, manager_code: str | None) -> Employee | None:
    if manager_code is None:
        return None
    try:
        manager = get_employee(db, manager_code)
    except NotFoundError:
        raise InvalidRequestError(
            f"Manager {normalize_code(manager_code)} does not exist."
        ) from None
    if manager.status != EmployeeStatus.ACTIVE:
        raise InvalidRequestError(f"Manager {manager.employee_code} is not an active employee.")
    return manager


def _next_employee_code(db: Session) -> str:
    # Codes are zero-padded (EMP0007), so the largest string is the largest number.
    last = db.scalar(select(func.max(Employee.employee_code)))
    number = int(last.removeprefix(CODE_PREFIX)) + 1 if last else 1
    return f"{CODE_PREFIX}{number:04d}"


def _commit(db: Session, conflict_message: str) -> None:
    # The checks above catch the normal cases. The database's unique constraints
    # are the final guard for two requests racing each other.
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(conflict_message) from None
