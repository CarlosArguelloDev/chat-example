from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError


@dataclass(frozen=True)
class LLMMessage:
    role: str
    content: str


@dataclass(frozen=True)
class LLMToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class LLMResponse:
    content: str
    finish_reason: str = "stop"
    tool_calls: list[LLMToolCall] = field(default_factory=list)


class AIProvider(ABC):
    @abstractmethod
    async def complete(
        self,
        messages: list[LLMMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMResponse:
        raise NotImplementedError

    @abstractmethod
    async def stream(
        self,
        messages: list[LLMMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[str]:
        raise NotImplementedError

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class DevelopmentAIProvider(AIProvider):
    """Deterministic provider for local development and tests without external credentials."""

    async def complete(
        self,
        messages: list[LLMMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMResponse:
        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        return LLMResponse(content=f"I received: {last_user}")

    async def stream(
        self,
        messages: list[LLMMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[str]:
        response = await self.complete(messages, tools=tools, timeout_seconds=timeout_seconds)
        for token in response.content.split(" "):
            yield token + " "

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        dimensions = get_settings().embedding_dimensions
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            values = [((digest[i % len(digest)] / 255.0) * 2.0) - 1.0 for i in range(dimensions)]
            vectors.append(values)
        return vectors


class OpenAICompatibleProvider(AIProvider):
    def __init__(self, settings: Settings) -> None:
        if settings.llm_api_key is None:
            raise ExternalServiceError("LLM_API_KEY is required for openai_compatible provider")
        self.settings = settings
        self.client = httpx.AsyncClient(
            base_url=settings.llm_base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {settings.llm_api_key.get_secret_value()}"},
            timeout=httpx.Timeout(settings.llm_timeout_seconds),
        )

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        wait=wait_exponential_jitter(initial=0.5, max=8),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    async def complete(
        self,
        messages: list[LLMMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        timeout_seconds: float | None = None,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.settings.llm_chat_model,
            "messages": [message.__dict__ for message in messages],
            "temperature": 0.2,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        try:
            response = await self.client.post(
                "/chat/completions",
                json=payload,
                timeout=timeout_seconds or self.settings.llm_timeout_seconds,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ExternalServiceError("AI provider chat completion failed") from exc

        body = response.json()
        choice = body["choices"][0]
        message = choice.get("message", {})
        tool_calls = [
            LLMToolCall(
                name=call["function"]["name"],
                arguments=call["function"].get("arguments", {}),
            )
            for call in message.get("tool_calls", [])
        ]
        return LLMResponse(
            content=message.get("content") or "",
            finish_reason=choice.get("finish_reason", "stop"),
            tool_calls=tool_calls,
        )

    async def stream(
        self,
        messages: list[LLMMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[str]:
        payload: dict[str, Any] = {
            "model": self.settings.llm_chat_model,
            "messages": [message.__dict__ for message in messages],
            "temperature": 0.2,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        try:
            async with self.client.stream(
                "POST",
                "/chat/completions",
                json=payload,
                timeout=timeout_seconds or self.settings.llm_timeout_seconds,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data: ") or line == "data: [DONE]":
                        continue
                    data = line.removeprefix("data: ")
                    if '"content"' in data:
                        import json

                        chunk = json.loads(data)
                        delta = chunk["choices"][0].get("delta", {})
                        if content := delta.get("content"):
                            yield content
        except httpx.HTTPError as exc:
            raise ExternalServiceError("AI provider streaming failed") from exc

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = await self.client.post(
                "/embeddings",
                json={"model": self.settings.llm_embedding_model, "input": texts},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ExternalServiceError("AI provider embedding request failed") from exc
        return [item["embedding"] for item in response.json()["data"]]


def build_ai_provider(settings: Settings | None = None) -> AIProvider:
    resolved = settings or get_settings()
    if resolved.llm_provider == "openai_compatible":
        return OpenAICompatibleProvider(resolved)
    return DevelopmentAIProvider()
