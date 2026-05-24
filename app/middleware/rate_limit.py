from __future__ import annotations

from fastapi import Request
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.exceptions import RateLimitError


class RateLimiter:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis
        self.settings = get_settings()

    async def check(self, request: Request, *, user_key: str | None = None) -> None:
        client_host = request.client.host if request.client else "unknown"
        identity = user_key or client_host
        key = f"rate:{identity}"
        count = await self.redis.incr(key)
        if count == 1:
            await self.redis.expire(key, 60)
        if count > self.settings.rate_limit_per_minute:
            raise RateLimitError("Too many requests")
