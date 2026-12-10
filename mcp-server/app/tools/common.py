"""Pieces shared by the tool modules."""

import re
from typing import Annotated

from pydantic import Field

from app.hrms_client import HRMSError

_CODE_RE = re.compile(r"^EMP\d{4}$")

# Annotated[...] + Field(description=...) puts the description into the tool's
# JSON schema, which is exactly what the LLM reads when filling in arguments.
EmployeeCode = Annotated[
    str, Field(description="Employee code in the form EMP0001 (EMP + 4 digits).")
]


def check_code(value: str) -> str:
    """Normalise ("emp0001" -> "EMP0001") and validate an employee code.

    A clear message that points to search_employees helps the AI recover when
    it only knows a person's name.
    """
    code = value.strip().upper()
    if not _CODE_RE.match(code):
        raise HRMSError(
            f"'{value}' is not a valid employee code. Codes look like EMP0001. "
            "If you only know the person's name, use search_employees first."
        )
    return code
