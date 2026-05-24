from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class IngestDocumentRequest(BaseModel):
    source: str = Field(min_length=1, max_length=500)
    title: str | None = Field(default=None, max_length=255)
    content: str = Field(min_length=1)
    metadata: dict[str, object] = Field(default_factory=dict)


class IngestDocumentResponse(BaseModel):
    document_id: UUID
    chunks_created: int


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=6, ge=1, le=20)


class SearchResult(BaseModel):
    document_id: UUID
    chunk_id: UUID
    content: str
    score: float
    metadata: dict[str, object] = Field(default_factory=dict)
