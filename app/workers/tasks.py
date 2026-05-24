from __future__ import annotations

import asyncio
from uuid import UUID

from app.core.database import AsyncSessionFactory
from app.rag.pipeline import RagPipeline
from app.repositories.documents import DocumentRepository
from app.services.llm import build_ai_provider
from app.workers.celery_app import celery_app


@celery_app.task(name="rag.ingest_document")
def ingest_document_task(
    *,
    user_id: str,
    source: str,
    content: str,
    title: str | None = None,
    metadata: dict[str, object] | None = None,
) -> dict[str, object]:
    return asyncio.run(
        _ingest_document(
            user_id=UUID(user_id),
            source=source,
            content=content,
            title=title,
            metadata=metadata or {},
        )
    )


async def _ingest_document(
    *,
    user_id: UUID,
    source: str,
    content: str,
    title: str | None,
    metadata: dict[str, object],
) -> dict[str, object]:
    async with AsyncSessionFactory() as session:
        pipeline = RagPipeline(DocumentRepository(session), build_ai_provider())
        document, chunks_created = await pipeline.ingest(
            user_id=user_id,
            source=source,
            content=content,
            title=title,
            metadata=metadata,
        )
        await session.commit()
        return {"document_id": str(document.id), "chunks_created": chunks_created}
