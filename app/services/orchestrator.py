from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from time import perf_counter
from uuid import UUID

import orjson
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.planner import ConversationPlanner
from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundError
from app.memory.compressor import ContextCompressor
from app.memory.manager import MemoryManager
from app.models.conversation import Channel, Conversation, Message, MessageRole, ToolInvocation, ToolStatus
from app.rag.pipeline import RagPipeline, RetrievedContext
from app.repositories.conversations import (
    ConversationRepository,
    MessageRepository,
    ToolInvocationRepository,
)
from app.repositories.documents import DocumentRepository
from app.repositories.memory import MemoryRepository
from app.services.llm import AIProvider, LLMMessage
from app.tools.base import ToolContext
from app.tools.registry import ToolRegistry


@dataclass
class OrchestrationResult:
    conversation_id: UUID
    message_id: UUID
    content: str
    finish_reason: str
    used_tools: list[str] = field(default_factory=list)
    citations: list[dict[str, object]] = field(default_factory=list)


class ConversationOrchestrator:
    def __init__(
        self,
        session: AsyncSession,
        ai_provider: AIProvider,
        *,
        settings: Settings | None = None,
        tool_registry: ToolRegistry | None = None,
        planner: ConversationPlanner | None = None,
    ) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.ai_provider = ai_provider
        self.conversations = ConversationRepository(session)
        self.messages = MessageRepository(session)
        self.tools = ToolInvocationRepository(session)
        self.memory = MemoryManager(MemoryRepository(session), ai_provider)
        self.rag = RagPipeline(DocumentRepository(session), ai_provider, self.settings)
        self.tool_registry = tool_registry or ToolRegistry()
        self.planner = planner or ConversationPlanner()
        self.compressor = ContextCompressor(ai_provider)

    async def respond(
        self,
        *,
        user_id: UUID,
        message: str,
        conversation_id: UUID | None,
        channel: Channel,
        use_tools: bool,
        use_rag: bool,
        metadata: dict[str, object] | None = None,
    ) -> OrchestrationResult:
        conversation = await self._get_or_create_conversation(user_id, conversation_id, channel)
        user_message = await self._persist_message(
            conversation.id,
            MessageRole.USER,
            message,
            metadata=metadata or {},
        )
        message_count = await self.messages.count_for_conversation(conversation.id)
        plan = self.planner.plan(
            message=message,
            message_count=message_count,
            rag_enabled=use_rag,
            tools_enabled=use_tools,
            compression_threshold=self.settings.context_compression_threshold,
        )
        tool_outputs = await self._execute_tools(plan.tool_names, conversation.id, user_message.id, user_id)
        retrieved = await self.rag.retrieve(user_id=user_id, query=message) if plan.use_rag else []
        prompt = await self._build_prompt(
            conversation=conversation,
            user_id=user_id,
            current_message=message,
            tool_outputs=tool_outputs,
            retrieved=retrieved,
        )
        response = await self.ai_provider.complete(prompt, timeout_seconds=self.settings.llm_timeout_seconds)
        assistant_message = await self._persist_message(
            conversation.id,
            MessageRole.ASSISTANT,
            response.content,
            metadata={"citations": self._citations(retrieved), "used_tools": list(tool_outputs)},
        )
        await self.memory.maybe_store_user_memory(
            user_id=user_id,
            conversation_id=conversation.id,
            user_message=message,
        )
        if plan.compress_context:
            conversation.summary = await self.compressor.summarize(
                conversation.summary,
                await self.messages.list_recent(conversation.id, limit=self.settings.max_context_messages),
            )
        await self.session.commit()
        return OrchestrationResult(
            conversation_id=conversation.id,
            message_id=assistant_message.id,
            content=response.content,
            finish_reason=response.finish_reason,
            used_tools=list(tool_outputs),
            citations=self._citations(retrieved),
        )

    async def stream_response(
        self,
        *,
        user_id: UUID,
        message: str,
        conversation_id: UUID | None,
        channel: Channel,
        use_tools: bool,
        use_rag: bool,
        metadata: dict[str, object] | None = None,
    ) -> AsyncIterator[dict[str, object]]:
        conversation = await self._get_or_create_conversation(user_id, conversation_id, channel)
        user_message = await self._persist_message(
            conversation.id,
            MessageRole.USER,
            message,
            metadata=metadata or {},
        )
        await self.session.commit()
        yield {"type": "conversation", "conversation_id": str(conversation.id)}

        message_count = await self.messages.count_for_conversation(conversation.id)
        plan = self.planner.plan(
            message=message,
            message_count=message_count,
            rag_enabled=use_rag,
            tools_enabled=use_tools,
            compression_threshold=self.settings.context_compression_threshold,
        )
        tool_outputs = await self._execute_tools(plan.tool_names, conversation.id, user_message.id, user_id)
        if tool_outputs:
            yield {"type": "tools", "data": {"used_tools": list(tool_outputs)}}
        retrieved = await self.rag.retrieve(user_id=user_id, query=message) if plan.use_rag else []
        if retrieved:
            yield {"type": "citations", "data": {"citations": self._citations(retrieved)}}
        prompt = await self._build_prompt(
            conversation=conversation,
            user_id=user_id,
            current_message=message,
            tool_outputs=tool_outputs,
            retrieved=retrieved,
        )
        chunks: list[str] = []
        async for delta in self.ai_provider.stream(
            prompt,
            timeout_seconds=self.settings.llm_timeout_seconds,
        ):
            chunks.append(delta)
            yield {"type": "delta", "delta": delta, "conversation_id": str(conversation.id)}
        content = "".join(chunks)
        assistant_message = await self._persist_message(
            conversation.id,
            MessageRole.ASSISTANT,
            content,
            metadata={"citations": self._citations(retrieved), "used_tools": list(tool_outputs)},
        )
        await self.memory.maybe_store_user_memory(
            user_id=user_id,
            conversation_id=conversation.id,
            user_message=message,
        )
        if plan.compress_context:
            conversation.summary = await self.compressor.summarize(
                conversation.summary,
                await self.messages.list_recent(conversation.id, limit=self.settings.max_context_messages),
            )
        await self.session.commit()
        yield {
            "type": "done",
            "conversation_id": str(conversation.id),
            "message_id": str(assistant_message.id),
            "data": {
                "finish_reason": "stop",
                "used_tools": list(tool_outputs),
                "citations": self._citations(retrieved),
            },
        }

    async def _get_or_create_conversation(
        self,
        user_id: UUID,
        conversation_id: UUID | None,
        channel: Channel,
    ) -> Conversation:
        if conversation_id is not None:
            conversation = await self.conversations.get_for_user(conversation_id, user_id)
            if conversation is None:
                raise NotFoundError("Conversation not found")
            return conversation
        return await self.conversations.add(
            Conversation(user_id=user_id, channel=channel.value, metadata_={"adapter": channel.value})
        )

    async def _persist_message(
        self,
        conversation_id: UUID,
        role: MessageRole,
        content: str,
        *,
        metadata: dict[str, object],
    ) -> Message:
        return await self.messages.add(
            Message(
                conversation_id=conversation_id,
                role=role.value,
                content=content,
                token_count=max(1, len(content) // 4),
                metadata_=metadata,
            )
        )

    async def _execute_tools(
        self,
        tool_names: list[str],
        conversation_id: UUID,
        message_id: UUID,
        user_id: UUID,
    ) -> dict[str, object]:
        outputs: dict[str, object] = {}
        for tool_name in tool_names:
            started = perf_counter()
            invocation = await self.tools.add(
                ToolInvocation(
                    conversation_id=conversation_id,
                    message_id=message_id,
                    tool_name=tool_name,
                    arguments={},
                    status=ToolStatus.STARTED.value,
                )
            )
            try:
                result = await self.tool_registry.execute(
                    tool_name,
                    {"timezone": "America/Mexico_City"} if tool_name == "current_time" else {},
                    ToolContext(user_id=str(user_id), conversation_id=str(conversation_id)),
                )
                invocation.result = result.model_dump()
                invocation.status = ToolStatus.SUCCEEDED.value
                outputs[tool_name] = result.model_dump()
            except Exception as exc:
                invocation.result = {"error": str(exc)}
                invocation.status = ToolStatus.FAILED.value
                outputs[tool_name] = {"error": str(exc)}
            finally:
                invocation.latency_ms = int((perf_counter() - started) * 1000)
        return outputs

    async def _build_prompt(
        self,
        *,
        conversation: Conversation,
        user_id: UUID,
        current_message: str,
        tool_outputs: dict[str, object],
        retrieved: list[RetrievedContext],
    ) -> list[LLMMessage]:
        memories = await self.memory.relevant_memories(user_id, current_message)
        recent_messages = await self.messages.list_recent(
            conversation.id,
            limit=self.settings.max_context_messages,
        )
        system_parts = [
            "You are a production SaaS chatbot assistant.",
            "Answer clearly, cite provided retrieval context when relevant, and never invent tool results.",
        ]
        if conversation.summary:
            system_parts.append(f"Conversation summary:\n{conversation.summary}")
        if memories:
            system_parts.append("Long-term memory:\n" + "\n".join(f"- {m.content}" for m in memories))
        if retrieved:
            system_parts.append(
                "Retrieval context:\n"
                + "\n\n".join(
                    f"[{index}] score={item.score:.3f} source={item.metadata.get('source')}\n{item.content}"
                    for index, item in enumerate(retrieved, start=1)
                )
            )
        if tool_outputs:
            system_parts.append(f"Tool outputs:\n{json.dumps(tool_outputs, default=str)}")

        messages = [LLMMessage(role="system", content="\n\n".join(system_parts))]
        for persisted in recent_messages:
            messages.append(LLMMessage(role=persisted.role, content=persisted.content))
        if not recent_messages or recent_messages[-1].content != current_message:
            messages.append(LLMMessage(role="user", content=current_message))
        return messages

    @staticmethod
    def _citations(retrieved: list[RetrievedContext]) -> list[dict[str, object]]:
        return [
            {
                "document_id": str(item.document_id),
                "chunk_id": str(item.chunk_id),
                "score": item.score,
                "metadata": item.metadata,
            }
            for item in retrieved
        ]


def encode_sse(event: dict[str, object]) -> bytes:
    return b"data: " + orjson.dumps(event) + b"\n\n"
