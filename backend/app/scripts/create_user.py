"""Create a user account from the command line.

Usage (from the backend/ folder, with the venv active):
    python -m app.scripts.create_user --email admin@example.com --name "Admin User" --role admin

You will be prompted for the password (input is hidden and not stored in
shell history). For automation, set the CREATE_USER_PASSWORD environment
variable instead.
"""

import argparse
import getpass
import os
import sys

from app.database.session import SessionLocal
from app.models.user import UserRole
from app.services.auth_service import AuthService, InvalidUserDataError, UserAlreadyExistsError


def _read_password() -> str:
    from_env = os.environ.get("CREATE_USER_PASSWORD")
    if from_env:
        return from_env
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Confirm password: "):
        sys.exit("Error: passwords do not match")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an AI HRMS Assistant user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True, help="Full name")
    parser.add_argument(
        "--role",
        choices=[role.value for role in UserRole],
        default=UserRole.EMPLOYEE.value,
    )
    args = parser.parse_args()

    password = _read_password()

    with SessionLocal() as db:
        try:
            user = AuthService(db).create_user(
                email=args.email, full_name=args.name, password=password, role=UserRole(args.role)
            )
        except (UserAlreadyExistsError, InvalidUserDataError) as exc:
            sys.exit(f"Error: {exc}")

    print(f"Created user {user.email} (role: {user.role.value}, id: {user.id})")


if __name__ == "__main__":
    main()
