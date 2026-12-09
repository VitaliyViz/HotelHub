from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import auth_error, current_user, get_session
from app.api.schemas import LoginRequest, RegistrationRequest, TokenResponse, UserResponse
from app.application.auth import AuthenticationService, InvalidCredentials
from app.infrastructure.models import User
from app.infrastructure.security import create_access_token, hash_password, verify_password
from app.infrastructure.user_repository import DuplicateEmail, UserRepository

router = APIRouter(prefix="/auth", tags=["authentication"])


def auth_service(session: Session) -> AuthenticationService:
    return AuthenticationService(UserRepository(session), hash_password, verify_password, create_access_token)


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
def register(body: RegistrationRequest, session: Session = Depends(get_session)):
    try:
        return auth_service(session).register(body.name, str(body.email), body.password)
    except DuplicateEmail:
        raise HTTPException(status_code=409, detail={"code": "duplicate_email", "message": "Email is already registered"}) from None


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, session: Session = Depends(get_session)):
    try:
        token = auth_service(session).login(body.email, body.password)
    except InvalidCredentials:
        raise auth_error(401, "invalid_credentials", "Invalid email or password") from None
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(current_user)):
    return user
