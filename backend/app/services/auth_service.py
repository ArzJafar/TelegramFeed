"""Authentication service."""

import asyncio
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    compute_expires_at,
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.models.user import User
from app.models.user_session import UserSession

_SETUP_LOCK = asyncio.Lock()
_PG_SETUP_ADVISORY_LOCK_KEY = 0x54464746


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def user_exists(self) -> bool:
        result = await self.session.execute(select(User).limit(1))
        return result.scalar_one_or_none() is not None

    async def create_admin(
        self,
        username: str,
        email: Optional[str],
        password: str,
        *,
        commit: bool = True,
    ) -> User:
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        self.session.add(user)
        await self.session.flush()
        if commit:
            await self.session.commit()
            await self.session.refresh(user)
        return user

    async def create_first_admin_if_missing(
        self, username: str, email: Optional[str], password: str
    ) -> Optional[User]:
        """Atomically create the first admin, returning None if setup already completed.

        Uses a process lock plus a PostgreSQL advisory transaction lock so concurrent
        setup requests (including from multiple API workers) cannot create two admins.
        """
        async with _SETUP_LOCK:
            bind = self.session.get_bind()
            dialect = getattr(getattr(bind, "dialect", None), "name", "")
            if dialect == "postgresql":
                await self.session.execute(
                    text("SELECT pg_advisory_xact_lock(:key)"),
                    {"key": _PG_SETUP_ADVISORY_LOCK_KEY},
                )
            if await self.user_exists():
                if dialect == "postgresql":
                    await self.session.rollback()
                return None
            try:
                user = await self.create_admin(
                    username, email, password, commit=dialect != "postgresql"
                )
            except IntegrityError:
                await self.session.rollback()
                return None
            if dialect == "postgresql":
                # Advisory lock is held until the transaction commits.
                await self.session.commit()
                await self.session.refresh(user)
            return user

    async def authenticate(self, username: str, password: str) -> Optional[User]:
        result = await self.session.execute(
            select(User).where(User.username == username, User.is_active.is_(True))
        )
        user = result.scalar_one_or_none()
        if not user:
            return None
        if not verify_password(password, user.password_hash):
            return None
        return user

    async def create_session(self, user: User) -> UserSession:
        await self.session.execute(
            update(UserSession)
            .where(UserSession.user_id == user.id, UserSession.is_active.is_(True))
            .values(is_active=False)
        )
        raw_token = generate_session_token()
        session = UserSession(
            user_id=user.id,
            session_token=hash_session_token(raw_token),
            expires_at=compute_expires_at(),
            is_active=True,
        )
        self.session.add(session)
        await self.session.commit()
        await self.session.refresh(session)
        # Transient attribute used to set the cookie; never persisted or logged.
        session.raw_token = raw_token
        return session

    async def get_session(self, token: str) -> Optional[UserSession]:
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(UserSession).where(
                UserSession.session_token == hash_session_token(token),
                UserSession.is_active.is_(True),
                UserSession.expires_at > now,
            )
        )
        return result.scalar_one_or_none()

    async def destroy_session(self, token: str) -> None:
        await self.session.execute(
            update(UserSession)
            .where(UserSession.session_token == hash_session_token(token))
            .values(is_active=False)
        )
        await self.session.commit()

    async def invalidate_user_sessions(self, user_id: int) -> None:
        await self.session.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.is_active.is_(True))
            .values(is_active=False)
        )
