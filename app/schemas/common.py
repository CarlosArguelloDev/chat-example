from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class APIError(BaseModel):
    code: str
    message: str
    details: dict[str, object] = {}


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    version: str
    checks: dict[str, str]


class TimestampedSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime
