"""Request and response shapes (Pydantic) of the mock HRMS API."""

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import (
    Employee,
    EmployeeStatus,
    EmploymentType,
    LeaveBalance,
    LeaveType,
    OnboardingTask,
    TaskStatus,
)

# Deliberately simple: something@something.tld, no spaces.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]{6,18}$")

Name = Field(min_length=1, max_length=50)
Label = Field(min_length=1, max_length=80)


def _check_email(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip().lower()
    if not _EMAIL_RE.match(value) or len(value) > 255:
        raise ValueError("must be a valid email address")
    return value


def _check_phone(value: str | None) -> str | None:
    if value is None:
        return None
    if not _PHONE_RE.match(value):
        raise ValueError("must be 7-19 digits, optionally starting with + (spaces and - allowed)")
    return value


class _Input(BaseModel):
    # extra="forbid": a misspelled field ("departmnt") is an error, not silently ignored.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EmployeeCreate(_Input):
    first_name: str = Name
    last_name: str = Name
    email: str
    phone: str | None = None
    department: str = Label
    designation: str = Label
    manager_code: str | None = None
    date_of_joining: date
    employment_type: EmploymentType = EmploymentType.FULL_TIME

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str | None) -> str | None:
        return _check_email(value)

    @field_validator("phone")
    @classmethod
    def _valid_phone(cls, value: str | None) -> str | None:
        return _check_phone(value)


# Only these may be cleared by sending null in an update; the rest is required data.
CLEARABLE_FIELDS = {"phone", "manager_code"}


class EmployeeUpdate(_Input):
    """Partial update: only the fields that are sent are changed."""

    first_name: str | None = Field(default=None, min_length=1, max_length=50)
    last_name: str | None = Field(default=None, min_length=1, max_length=50)
    email: str | None = None
    phone: str | None = None
    department: str | None = Field(default=None, min_length=1, max_length=80)
    designation: str | None = Field(default=None, min_length=1, max_length=80)
    manager_code: str | None = None
    date_of_joining: date | None = None
    employment_type: EmploymentType | None = None
    status: EmployeeStatus | None = None

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str | None) -> str | None:
        return _check_email(value)

    @field_validator("phone")
    @classmethod
    def _valid_phone(cls, value: str | None) -> str | None:
        return _check_phone(value)

    @model_validator(mode="after")
    def _check(self) -> "EmployeeUpdate":
        if not self.model_fields_set:
            raise ValueError("send at least one field to update")
        cleared = [
            name
            for name in self.model_fields_set
            if getattr(self, name) is None and name not in CLEARABLE_FIELDS
        ]
        if cleared:
            raise ValueError(f"these fields cannot be empty: {', '.join(sorted(cleared))}")
        return self


class EmployeeOut(BaseModel):
    employee_code: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str | None
    department: str
    designation: str
    manager_code: str | None
    manager_name: str | None
    date_of_joining: date
    employment_type: EmploymentType
    status: EmployeeStatus
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, e: Employee) -> "EmployeeOut":
        return cls(
            employee_code=e.employee_code,
            first_name=e.first_name,
            last_name=e.last_name,
            full_name=e.full_name,
            email=e.email,
            phone=e.phone,
            department=e.department,
            designation=e.designation,
            manager_code=e.manager.employee_code if e.manager else None,
            manager_name=e.manager.full_name if e.manager else None,
            date_of_joining=e.date_of_joining,
            employment_type=e.employment_type,
            status=e.status,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )


class OnboardingTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    owner: str
    status: TaskStatus
    completed_at: datetime | None


class OnboardingStatusOut(BaseModel):
    employee_code: str
    employee_name: str
    status: Literal["not_started", "in_progress", "completed"]
    total_tasks: int
    completed_tasks: int
    progress_percent: int
    tasks: list[OnboardingTaskOut]

    @classmethod
    def from_model(cls, e: Employee) -> "OnboardingStatusOut":
        tasks: list[OnboardingTask] = e.onboarding_tasks
        done = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
        if not tasks:
            status = "not_started"
        elif done == len(tasks):
            status = "completed"
        else:
            status = "in_progress"
        return cls(
            employee_code=e.employee_code,
            employee_name=e.full_name,
            status=status,
            total_tasks=len(tasks),
            completed_tasks=done,
            progress_percent=round(100 * done / len(tasks)) if tasks else 0,
            tasks=[OnboardingTaskOut.model_validate(t) for t in tasks],
        )


class TaskUpdate(_Input):
    status: TaskStatus


class LeaveBalanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    leave_type: LeaveType
    entitled_days: int
    used_days: int
    remaining_days: int


class LeaveSummaryOut(BaseModel):
    employee_code: str
    employee_name: str
    year: int
    balances: list[LeaveBalanceOut]

    @classmethod
    def from_model(cls, e: Employee, year: int, rows: list[LeaveBalance]) -> "LeaveSummaryOut":
        return cls(
            employee_code=e.employee_code,
            employee_name=e.full_name,
            year=year,
            balances=[LeaveBalanceOut.model_validate(r) for r in rows],
        )
