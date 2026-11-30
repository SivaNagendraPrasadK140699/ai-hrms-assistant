"""User authentication and account creation."""

import logging
import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import burn_password_check_time, hash_password, verify_password
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserAlreadyExistsError(Exception):
    pass


class InvalidUserDataError(ValueError):
    pass


class RegistrationClosedError(Exception):
    pass


def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_user_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == normalize_email(email)))

    def authenticate(self, email: str, password: str) -> User | None:
        """Return the user if the credentials are valid and the account is active.

        Every failure returns None. The caller must show ONE generic message,
        so attackers cannot tell "no such email" from "wrong password".
        """
        user = self.get_user_by_email(email)
        if user is None:
            burn_password_check_time(password)
            logger.info("Login failed: unknown email")
            return None
        if not verify_password(password, user.hashed_password):
            logger.info("Login failed: wrong password for user %s", user.id)
            return None
        if not user.is_active:
            logger.info("Login failed: inactive user %s", user.id)
            return None
        logger.info("Login succeeded for user %s", user.id)
        return user

    def register(self, email: str, full_name: str, password: str) -> User:
        """Self-registration from the public Register page.

        The role is ALWAYS employee. It is not a parameter on purpose: nothing
        the browser sends can create an HR or admin account.
        """
        settings = get_settings()
        if not settings.allow_registration:
            raise RegistrationClosedError("Registration is disabled. Contact your HR team.")

        allowed_domains = settings.allowed_email_domain_list
        domain = normalize_email(email).rpartition("@")[2]
        if allowed_domains and domain not in allowed_domains:
            raise InvalidUserDataError("Please register with your company email address")

        return self.create_user(email, full_name, password, role=UserRole.EMPLOYEE)

    def create_user(
        self, email: str, full_name: str, password: str, role: UserRole = UserRole.EMPLOYEE
    ) -> User:
        email = normalize_email(email)
        full_name = full_name.strip()

        if not _EMAIL_PATTERN.match(email):
            raise InvalidUserDataError(f"Invalid email address: {email!r}")
        if not full_name:
            raise InvalidUserDataError("Full name is required")
        if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
            raise InvalidUserDataError(
                f"Password must be {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters"
            )
        if self.get_user_by_email(email) is not None:
            raise UserAlreadyExistsError(f"A user with email {email} already exists")

        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role=role,
        )
        self.db.add(user)
        try:
            self.db.commit()
        except IntegrityError:
            # Two simultaneous registrations with the same email both passed the
            # check above; the database's unique index stopped the second one.
            self.db.rollback()
            raise UserAlreadyExistsError(f"A user with email {email} already exists")
        logger.info("Created user %s with role %s", user.id, role.value)
        return user
