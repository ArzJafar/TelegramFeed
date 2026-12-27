"""Authentication endpoints."""

from fastapi import APIRouter, Cookie, Depends, Response, status
from fastapi.exceptions import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    SetupRequest,
    SetupResponse,
    SetupStatus,
    UserOut,
    UserUpdate,
)
from app.services.auth_service import AuthService
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        key=s.session_cookie_name,
        value=token,
        httponly=True,
        secure=s.environment == "production",
        samesite=s.session_cookie_samesite,
        max_age=s.session_ttl_seconds,
        path="/",
    )


@router.get("/status", response_model=SetupStatus, tags=["auth"])
async def auth_status(session: AsyncSession = Depends(get_db)):
    """Public first-run status: whether an administrator account still needs to be created."""
    auth_service = AuthService(session)
    return SetupStatus(setup_required=not await auth_service.user_exists())


@router.post(
    "/setup",
    response_model=SetupResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["auth"],
)
async def setup(
    payload: SetupRequest,
    response: Response,
    session: AsyncSession = Depends(get_db),
):
    """Create the first administrator account. Only allowed when no users exist."""
    auth_service = AuthService(session)
    if await auth_service.user_exists():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Setup already completed")
    user = await auth_service.create_admin(payload.username, payload.email, payload.password)
    user_session = await auth_service.create_session(user)
    _set_session_cookie(response, user_session.session_token)
    return SetupResponse(user=UserOut.model_validate(user))


@router.post("/login", response_model=LoginResponse, tags=["auth"])
async def login(
    payload: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_db),
):
    """Create a session and set the session cookie."""
    auth_service = AuthService(session)
    user = await auth_service.authenticate(payload.username, payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    user_session = await auth_service.create_session(user)
    _set_session_cookie(response, user_session.session_token)
    return LoginResponse(user=UserOut.model_validate(user))


@router.post("/logout", tags=["auth"])
async def logout(
    response: Response,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    session_token: str | None = Cookie(default=None, alias=get_settings().session_cookie_name),
):
    """Destroy the current session."""
    s = get_settings()
    auth_service = AuthService(session)
    if session_token:
        await auth_service.destroy_session(session_token)
    response.delete_cookie(key=s.session_cookie_name, path="/")
    return {"detail": "logged out"}


@router.get("/me", response_model=UserOut, tags=["auth"])
async def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut, tags=["auth"])
async def update_me(
    payload: UserUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_service = UserService(session)
    if payload.password:
        current_user = await user_service.update_password(current_user, payload.password)
    if payload.email is not None:
        current_user.email = payload.email
        await session.commit()
        await session.refresh(current_user)
    return UserOut.model_validate(current_user)
