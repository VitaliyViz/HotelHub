from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.infrastructure.database import create_session_factory
from app.infrastructure.models import User
from app.infrastructure.security import decode_access_token
from app.infrastructure.user_repository import UserRepository

bearer = HTTPBearer(auto_error=False, scheme_name="BearerAuth", bearerFormat="JWT")


@lru_cache
def session_factory():
    return create_session_factory()


def get_session():
    with session_factory()() as session:
        yield session


def auth_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message}, headers={"WWW-Authenticate": "Bearer"} if status == 401 else None)


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), session: Session = Depends(get_session)) -> User:
    if credentials is None:
        raise auth_error(401, "unauthorized", "Valid authentication credentials are required")
    try:
        user_id: UUID = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise auth_error(401, "unauthorized", "Valid authentication credentials are required") from None
    user = UserRepository(session).by_id(user_id)
    if user is None:
        raise auth_error(401, "unauthorized", "Valid authentication credentials are required")
    return user


def require_customer(user: User = Depends(current_user)) -> User:
    if user.role != "Customer":
        raise auth_error(403, "forbidden", "Customer access required")
    return user


def require_administrator(user: User = Depends(current_user)) -> User:
    if user.role != "Administrator":
        raise auth_error(403, "forbidden", "Administrator access required")
    return user
