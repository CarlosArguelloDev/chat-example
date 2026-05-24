from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.exceptions import AuthenticationError
from app.core.redis import get_redis
from app.core.security import decode_access_token
from app.models.user import User
from app.repositories.users import UserRepository
from app.services.llm import AIProvider, build_ai_provider

bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Missing bearer token")
    user_id = decode_access_token(credentials.credentials)
    user = await UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("Authenticated user not found")
    return user


UserDep = Annotated[User, Depends(get_current_user)]


async def get_ai_provider() -> AIProvider:
    return build_ai_provider()


AIDep = Annotated[AIProvider, Depends(get_ai_provider)]
