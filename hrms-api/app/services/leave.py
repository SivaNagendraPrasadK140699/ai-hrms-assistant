"""Leave balances.

The entitlements match section 3 of the sample HR policy PDF used for RAG,
so the assistant's policy answers and the HRMS data agree.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee, LeaveBalance, LeaveType

LEAVE_ENTITLEMENTS: dict[LeaveType, int] = {
    LeaveType.ANNUAL: 18,
    LeaveType.CASUAL: 8,
    LeaveType.SICK: 10,
}


def get_leave_balances(
    db: Session, employee: Employee, year: int | None = None
) -> tuple[int, list[LeaveBalance]]:
    """Return (year, balances). The year defaults to the current year."""
    year = year or date.today().year
    rows = db.scalars(
        select(LeaveBalance)
        .where(LeaveBalance.employee_id == employee.id, LeaveBalance.year == year)
        .order_by(LeaveBalance.leave_type)
    )
    return year, list(rows)
