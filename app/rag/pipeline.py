from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.core.config import Settings, get_settings
from app.models.document import Document, DocumentChunk
from app.rag.chunking import TextChunker
from app.repositories.documents import DocumentRepository
from app.services.llm import AIProvider


@dataclass(frozen=True)
class RetrievedContext:
    content: str
    score: float
    document_id: UUID
    chunk_id: UUID
    metadata: dict[str, object]


class RagPipeline:
    def __init__(
        self,
        repository: DocumentRepository,
        ai_provider: AIProvider,
        settings: Settings | None = None,
    ) -> None:
        self.repository = repository
        self.ai_provider = ai_provider
        self.settings = settings or get_settings()
        self.chunker = TextChunker()

    async def ingest(
        self,
        *,
        user_id: UUID,
        source: str,
        content: str,
        title: str | None,
        metadata: dict[str, object],
    ) -> tuple[Document, int]:
        document = await self.repository.add(
            Document(user_id=user_id, source=source, title=title, metadata_=metadata)
        )
        chunks = self.chunker.split(content)
        embeddings = await self.ai_provider.embed(chunks)
        for index, (chunk_content, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            await self.repository.add_chunk(
                DocumentChunk(
                    document_id=document.id,
                    content=chunk_content,
                    chunk_index=index,
                    embedding=embedding,
                    metadata_={"source": source, "title": title, **metadata},
                )
            )
        return document, len(chunks)

    async def retrieve(self, *, user_id: UUID, query: str, top_k: int | None = None) -> list[RetrievedContext]:
        embedding = (await self.ai_provider.embed([query]))[0]
        matches = await self.repository.search_chunks(
            user_id,
            embedding,
            top_k=top_k or self.settings.rag_top_k,
            threshold=self.settings.rag_similarity_threshold,
        )
        return [
            RetrievedContext(
                content=chunk.content,
                score=score,
                document_id=chunk.document_id,
                chunk_id=chunk.id,
                metadata=chunk.metadata_,
            )
            for chunk, score in matches
        ]
