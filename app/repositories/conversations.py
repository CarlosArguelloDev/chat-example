from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation, Message, ToolInvocation
from app.repositories.base import Repository


class ConversationRepository(Repository[Conversation]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def get_for_user(self, conversation_id: UUID, user_id: UUID) -> Conversation | None:
        result = await self.session.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: UUID, *, limit: int = 50) -> list[Conversation]:
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
        return list(result.scalars())


class MessageRepository(Repository[Message]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def list_recent(self, conversation_id: UUID, *, limit: int) -> list[Message]:
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        return list(reversed(result.scalars().all()))

    async def count_for_conversation(self, conversation_id: UUID) -> int:
        result = await self.session.execute(
            select(func.count(Message.id)).where(Message.conversation_id == conversation_id)
        )
        return int(result.scalar_one())


class ToolInvocationRepository(Repository[ToolInvocation]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)
