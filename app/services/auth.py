from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ValidationAppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.users import UserRepository


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def register(self, *, email: str, password: str) -> User:
        normalized = email.lower()
        if await self.users.get_by_email(normalized):
            raise ValidationAppError("A user with this email already exists")
        user = User(email=normalized, hashed_password=hash_password(password))
        await self.users.add(user)
        await self.session.commit()
        return user

    async def login(self, *, email: str, password: str) -> str:
        user = await self.users.get_by_email(email.lower())
        if user is None or not verify_password(password, user.hashed_password):
            raise AuthenticationError("Invalid email or password")
        if not user.is_active:
            raise AuthenticationError("User account is disabled")
        return create_access_token(user.id)
