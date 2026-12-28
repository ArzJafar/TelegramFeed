"""Authentication endpoints."""

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from fastapi.exceptions import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import auth_rate_limiter
from app.core.security import hash_password, verify_password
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
from app.services.audit_service import record_audit
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        key=s.session_cookie_name,
        value=token,
        httponly=True,
        secure=s.cookie_secure,
        samesite=s.session_cookie_samesite,
        max_age=s.session_ttl_seconds,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(
        key=s.session_cookie_name,
        path="/",
        secure=s.cookie_secure,
        httponly=True,
        samesite=s.session_cookie_samesite,
    )


def _client_ip(request: Request) -> str:
    return request.client.host if request.client is not None else "unknown"


def _enforce_rate_limit(key: str, *, limit: int | None = None) -> None:
    s = get_settings()
    allowed, retry_after = auth_rate_limiter.check(
        key,
        limit or s.auth_rate_limit_attempts,
        s.auth_rate_limit_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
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
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
):
    """Create the first administrator account. Only allowed when no users exist."""
    _enforce_rate_limit(f"setup:{_client_ip(request)}")
    auth_service = AuthService(session)
    user = await auth_service.create_first_admin_if_missing(
        payload.username, payload.email, payload.password
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Setup already completed")
    user_session = await auth_service.create_session(user)
    _set_session_cookie(response, user_session.raw_token)  # type: ignore[attr-defined]
    await record_audit(
        session,
        action="auth.setup",
        user_id=user.id,
        target=user.username,
        ip_address=_client_ip(request),
    )
    return SetupResponse(user=UserOut.model_validate(user))


@router.post("/login", response_model=LoginResponse, tags=["auth"])
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
):
    """Create a session and set the session cookie."""
    rate_key = f"login:{_client_ip(request)}:{payload.username.strip().lower()}"
    _enforce_rate_limit(rate_key)
    auth_service = AuthService(session)
    user = await auth_service.authenticate(payload.username, payload.password)
    if not user:
        await record_audit(
            session,
            action="auth.login_failed",
            target=payload.username.strip()[:255],
            ip_address=_client_ip(request),
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    auth_rate_limiter.reset(rate_key)
    user_session = await auth_service.create_session(user)
    _set_session_cookie(response, user_session.raw_token)  # type: ignore[attr-defined]
    await record_audit(
        session,
        action="auth.login",
        user_id=user.id,
        target=user.username,
        ip_address=_client_ip(request),
    )
    return LoginResponse(user=UserOut.model_validate(user))


@router.post("/logout", tags=["auth"])
async def logout(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    session_token: str | None = Cookie(default=None, alias=get_settings().session_cookie_name),
):
    """Destroy the current session."""
    auth_service = AuthService(session)
    if session_token:
        await auth_service.destroy_session(session_token)
    await record_audit(
        session,
        action="auth.logout",
        user_id=current_user.id,
        target=current_user.username,
        ip_address=_client_ip(request),
    )
    _clear_session_cookie(response)
    return {"detail": "logged out"}


@router.get("/me", response_model=UserOut, tags=["auth"])
async def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut, tags=["auth"])
async def update_me(
    payload: UserUpdate,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    auth_service = AuthService(session)
    fields = payload.model_dump(exclude_unset=True)

    # Validate the current password before mutating anything (including email).
    if "password" in fields and fields["password"] is not None:
        _enforce_rate_limit(f"password:{current_user.id}:{_client_ip(request)}")
        if not payload.current_password or not verify_password(
            payload.current_password, current_user.password_hash
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect",
            )

    email_changed = False
    if "email" in fields:
        new_email = fields["email"]
        if new_email != current_user.email:
            if new_email is not None:
                existing = await session.execute(
                    select(User).where(User.email == new_email, User.id != current_user.id)
                )
                if existing.scalar_one_or_none() is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT, detail="Email already in use"
                    )
            current_user.email = new_email
            email_changed = True

    password_changed = "password" in fields and fields["password"] is not None
    if password_changed:
        current_user.password_hash = hash_password(fields["password"])

    try:
        await session.commit()
        await session.refresh(current_user)
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already in use"
        ) from None

    if password_changed:
        # Revoke all existing sessions, then issue a fresh one for this client.
        await auth_service.invalidate_user_sessions(current_user.id)
        new_session = await auth_service.create_session(current_user)
        _set_session_cookie(response, new_session.raw_token)  # type: ignore[attr-defined]

    await record_audit(
        session,
        action="auth.update_me",
        user_id=current_user.id,
        target=current_user.username,
        meta={"email_changed": email_changed, "password_changed": password_changed},
        ip_address=_client_ip(request),
    )
    return UserOut.model_validate(current_user)
