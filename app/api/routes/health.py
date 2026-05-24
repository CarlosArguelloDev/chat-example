from __future__ import annotations

from fastapi import APIRouter
from redis.asyncio import Redis
from sqlalchemy import text

from app.api.deps import RedisDep, SessionDep
from app.core.config import get_settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(session: SessionDep, redis: RedisDep) -> HealthResponse:
    checks: dict[str, str] = {}
    try:
        await session.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "error"
    try:
        await redis.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"
    status = "ok" if all(value == "ok" for value in checks.values()) else "degraded"
    settings = get_settings()
    return HealthResponse(
        status=status,
        app=settings.app_name,
        environment=settings.environment,
        version="0.1.0",
        checks=checks,
    )


@router.get("/ready")
async def ready() -> dict[str, str]:
    return {"status": "ready"}
