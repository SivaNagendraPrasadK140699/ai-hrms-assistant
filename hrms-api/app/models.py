"""Tables of the mock HRMS: employees, onboarding tasks and leave balances.

Employees are identified to the outside world by `employee_code` (EMP0001),
never by the internal integer id, just like most real HRMS systems.
"""

import enum
from datetime import date, datetime, timezone

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EmploymentType(str, enum.Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERN = "intern"


class EmployeeStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"  # left the company; records are kept, never deleted


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"


class LeaveType(str, enum.Enum):
    ANNUAL = "annual"
    CASUAL = "casual"
    SICK = "sick"


def _enum(enum_cls: type[enum.Enum]) -> Enum:
    # Store the lowercase value ("full_time") as plain text, not a Postgres ENUM type.
    return Enum(
        enum_cls,
        native_enum=False,
        length=20,
        values_callable=lambda members: [m.value for m in members],
    )


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    department: Mapped[str] = mapped_column(String(80))
    designation: Mapped[str] = mapped_column(String(80))
    manager_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL")
    )
    date_of_joining: Mapped[date] = mapped_column(Date)
    employment_type: Mapped[EmploymentType] = mapped_column(
        _enum(EmploymentType), default=EmploymentType.FULL_TIME
    )
    status: Mapped[EmployeeStatus] = mapped_column(
        _enum(EmployeeStatus), default=EmployeeStatus.ACTIVE
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    # remote_side tells SQLAlchemy which end of the self-reference is the "one" side.
    manager: Mapped["Employee | None"] = relationship(remote_side=[id])
    onboarding_tasks: Mapped[list["OnboardingTask"]] = relationship(
        back_populates="employee",
        cascade="all, delete-orphan",
        order_by="OnboardingTask.sort_order",
    )
    leave_balances: Mapped[list["LeaveBalance"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class OnboardingTask(Base):
    """One checklist item. "Starting onboarding" creates the standard checklist."""

    __tablename__ = "onboarding_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    owner: Mapped[str] = mapped_column(String(50))  # who does it: Employee, HR, IT, Manager
    status: Mapped[TaskStatus] = mapped_column(_enum(TaskStatus), default=TaskStatus.PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    employee: Mapped[Employee] = relationship(back_populates="onboarding_tasks")


class LeaveBalance(Base):
    """Leave entitlement and usage for one employee, leave type and year."""

    __tablename__ = "leave_balances"
    __table_args__ = (UniqueConstraint("employee_id", "leave_type", "year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), index=True
    )
    leave_type: Mapped[LeaveType] = mapped_column(_enum(LeaveType))
    year: Mapped[int] = mapped_column(Integer)
    entitled_days: Mapped[int] = mapped_column(Integer)
    used_days: Mapped[int] = mapped_column(Integer, default=0)

    employee: Mapped[Employee] = relationship(back_populates="leave_balances")

    @property
    def remaining_days(self) -> int:
        return self.entitled_days - self.used_days
