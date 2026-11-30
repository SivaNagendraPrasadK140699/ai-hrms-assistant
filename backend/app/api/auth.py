"""Authentication endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import create_access_token
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.services.auth_service import (
    AuthService,
    InvalidUserDataError,
    RegistrationClosedError,
    UserAlreadyExistsError,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id),
        expires_in=get_settings().access_token_expire_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create an employee account and log in immediately."""
    try:
        user = AuthService(db).register(payload.email, payload.full_name, payload.password)
    except RegistrationClosedError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc))
    except UserAlreadyExistsError:
        # Trade-off: this tells a visitor the email is registered. Acceptable
        # for an internal HRMS; a public app might send a verification email instead.
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="An account with this email already exists"
        )
    except InvalidUserDataError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))

    return _token_response(user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange email + password for an access token."""
    user = AuthService(db).authenticate(payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    return _token_response(user)


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    """Return the logged-in user. The frontend calls this on page load to
    check whether a stored token is still valid."""
    return current_user
