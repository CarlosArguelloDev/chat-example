from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentChunk
from app.repositories.base import Repository


class DocumentRepository(Repository[Document]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def add_chunk(self, chunk: DocumentChunk) -> DocumentChunk:
        self.session.add(chunk)
        await self.session.flush()
        return chunk

    async def search_chunks(
        self,
        user_id: UUID,
        embedding: list[float],
        *,
        top_k: int,
        threshold: float,
    ) -> list[tuple[DocumentChunk, float]]:
        distance = DocumentChunk.embedding.cosine_distance(embedding).label("distance")
        result = await self.session.execute(
            select(DocumentChunk, distance)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(Document.user_id == user_id)
            .order_by(distance)
            .limit(top_k)
        )
        rows = result.all()
        matches: list[tuple[DocumentChunk, float]] = []
        for chunk, distance_value in rows:
            score = 1.0 - float(distance_value)
            if score >= threshold:
                matches.append((chunk, score))
        return matches
