from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, HTTPException, status
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.api.dependencies import CurrentUser, SessionDep
from app.api.schemas import LoginRequest, RegisterRequest, TokenRead, UserRead
from app.core.config import get_settings
from app.core.transactions import commit_or_rollback
from app.models import User, UserRole
from app.repositories import SqlUserRepository
from app.services import ConflictError

router = APIRouter(prefix="/auth", tags=["authentication"])
password_hash = PasswordHash.recommended()


def create_access_token(user: User) -> str:
    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.jwt_access_token_minutes)
    return jwt.encode(
        {"sub": str(user.id), "exp": expires_at},
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, session: SessionDep):
    repository = SqlUserRepository(session)
    email = str(payload.email).lower()
    if repository.get_by_email(email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    user = User(email=email, hashed_password=password_hash.hash(payload.password), role=UserRole.CLIENT)
    try:
        user = commit_or_rollback(session, lambda: repository.add(user))
    except ConflictError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.") from error
    return UserRead.from_user(user)


@router.post("/login", response_model=TokenRead)
def login(payload: LoginRequest, session: SessionDep):
    user = SqlUserRepository(session).get_by_email(str(payload.email).lower())
    try:
        password_matches = user is not None and password_hash.verify(payload.password, user.hashed_password)
    except UnknownHashError:
        password_matches = False
    if not password_matches:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenRead(access_token=create_access_token(user))


@router.get("/me", response_model=UserRead)
def read_current_user(user: CurrentUser):
    return UserRead.from_user(user)
