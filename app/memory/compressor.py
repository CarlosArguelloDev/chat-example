from __future__ import annotations

from app.models.conversation import Message
from app.services.llm import AIProvider, LLMMessage


class ContextCompressor:
    def __init__(self, ai_provider: AIProvider) -> None:
        self.ai_provider = ai_provider

    async def summarize(self, current_summary: str | None, messages: list[Message]) -> str:
        content = "\n".join(f"{message.role}: {message.content}" for message in messages)
        prompt = [
            LLMMessage(
                role="system",
                content=(
                    "Create a compact, factual conversation summary for future context. "
                    "Preserve user preferences, decisions, entities, and unresolved tasks."
                ),
            ),
            LLMMessage(
                role="user",
                content=f"Existing summary:\n{current_summary or '(none)'}\n\nNew messages:\n{content}",
            ),
        ]
        response = await self.ai_provider.complete(prompt, timeout_seconds=30)
        return response.content.strip()
