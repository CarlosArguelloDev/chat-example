from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import Memory
from app.repositories.base import Repository


class MemoryRepository(Repository[Memory]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def list_relevant(self, user_id: UUID, *, limit: int = 8) -> list[Memory]:
        result = await self.session.execute(
            select(Memory)
            .where(Memory.user_id == user_id)
            .order_by(Memory.importance.desc(), Memory.updated_at.desc())
            .limit(limit)
        )
        return list(result.scalars())
