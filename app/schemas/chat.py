from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field


class ChatChannel(StrEnum):
    REST = "rest"
    WEBSOCKET = "websocket"
    WHATSAPP = "whatsapp"
    DISCORD = "discord"
    VOICE = "voice"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: UUID | None = None
    channel: ChatChannel = ChatChannel.REST
    stream: bool = True
    use_tools: bool = True
    use_rag: bool = True
    metadata: dict[str, object] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    conversation_id: UUID
    message_id: UUID
    content: str
    finish_reason: str
    used_tools: list[str] = Field(default_factory=list)
    citations: list[dict[str, object]] = Field(default_factory=list)


class ConversationRead(BaseModel):
    id: UUID
    channel: str
    title: str | None
    summary: str | None
    created_at: datetime
    updated_at: datetime


class MessageRead(BaseModel):
    id: UUID
    role: str
    content: str
    created_at: datetime
    metadata: dict[str, object] = Field(default_factory=dict)


class StreamEvent(BaseModel):
    type: str
    conversation_id: UUID | None = None
    message_id: UUID | None = None
    delta: str | None = None
    data: dict[str, object] = Field(default_factory=dict)
