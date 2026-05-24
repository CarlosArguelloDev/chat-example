from __future__ import annotations

from uuid import UUID

from app.models.memory import Memory, MemoryKind
from app.repositories.memory import MemoryRepository
from app.services.llm import AIProvider


class MemoryManager:
    def __init__(self, repository: MemoryRepository, ai_provider: AIProvider) -> None:
        self.repository = repository
        self.ai_provider = ai_provider

    async def relevant_memories(self, user_id: UUID, message: str) -> list[Memory]:
        return await self.repository.list_relevant(user_id, limit=8)

    async def maybe_store_user_memory(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID,
        user_message: str,
    ) -> Memory | None:
        lowered = user_message.lower()
        signals = ("remember", "my name is", "i prefer", "call me", "i like", "i work")
        if not any(signal in lowered for signal in signals):
            return None
        embedding = (await self.ai_provider.embed([user_message]))[0]
        memory = Memory(
            user_id=user_id,
            conversation_id=conversation_id,
            kind=MemoryKind.FACT.value,
            content=user_message,
            importance=0.8,
            embedding=embedding,
        )
        return await self.repository.add(memory)
