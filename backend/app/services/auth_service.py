"""Authentication service."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    compute_expires_at,
    generate_session_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.models.user_session import UserSession


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def user_exists(self) -> bool:
        result = await self.session.execute(select(User).limit(1))
        return result.scalar_one_or_none() is not None

    async def create_admin(self, username: str, email: Optional[str], password: str) -> User:
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        self.session.add(user)
        await self.session.flush()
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
        session = UserSession(
            user_id=user.id,
            session_token=generate_session_token(),
            expires_at=compute_expires_at(),
            is_active=True,
        )
        self.session.add(session)
        await self.session.commit()
        await self.session.refresh(session)
        return session

    async def get_session(self, token: str) -> Optional[UserSession]:
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(UserSession).where(
                UserSession.session_token == token,
                UserSession.is_active.is_(True),
                UserSession.expires_at > now,
            )
        )
        return result.scalar_one_or_none()

    async def destroy_session(self, token: str) -> None:
        await self.session.execute(
            update(UserSession).where(UserSession.session_token == token).values(is_active=False)
        )
        await self.session.commit()
