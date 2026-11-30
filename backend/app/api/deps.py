"""Shared FastAPI dependencies.

Add `current_user: User = Depends(get_current_user)` to any route to require
a valid login. FastAPI runs this before the route body; if it raises, the
route never executes.
"""

import logging

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import InvalidTokenError, decode_access_token
from app.database.session import get_db
from app.models.user import User

logger = logging.getLogger(__name__)

# Reads "Authorization: Bearer <token>" and adds the "Authorize" button to
# Swagger. auto_error=False so we can return our own consistent 401.
_bearer_scheme = HTTPBearer(auto_error=False)

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated or session expired. Please log in again.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise _UNAUTHORIZED

    try:
        user_id = decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        logger.info("Rejected token: %s", exc)
        raise _UNAUTHORIZED

    # The token is valid, but the user may have been deactivated or deleted
    # since it was issued, so always check the database.
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _UNAUTHORIZED
    return user
