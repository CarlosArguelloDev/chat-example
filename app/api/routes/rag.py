from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import AIDep, SessionDep, UserDep
from app.rag.pipeline import RagPipeline
from app.repositories.documents import DocumentRepository
from app.schemas.rag import (
    IngestDocumentRequest,
    IngestDocumentResponse,
    SearchRequest,
    SearchResult,
)

router = APIRouter(prefix="/rag", tags=["rag"])


@router.post("/documents", response_model=IngestDocumentResponse, status_code=201)
async def ingest_document(
    payload: IngestDocumentRequest,
    session: SessionDep,
    user: UserDep,
    ai_provider: AIDep,
) -> IngestDocumentResponse:
    pipeline = RagPipeline(DocumentRepository(session), ai_provider)
    document, chunks_created = await pipeline.ingest(
        user_id=user.id,
        source=payload.source,
        title=payload.title,
        content=payload.content,
        metadata=payload.metadata,
    )
    await session.commit()
    return IngestDocumentResponse(document_id=document.id, chunks_created=chunks_created)


@router.post("/search", response_model=list[SearchResult])
async def search(
    payload: SearchRequest,
    session: SessionDep,
    user: UserDep,
    ai_provider: AIDep,
) -> list[SearchResult]:
    pipeline = RagPipeline(DocumentRepository(session), ai_provider)
    results = await pipeline.retrieve(user_id=user.id, query=payload.query, top_k=payload.top_k)
    return [
        SearchResult(
            document_id=result.document_id,
            chunk_id=result.chunk_id,
            content=result.content,
            score=result.score,
            metadata=result.metadata,
        )
        for result in results
    ]
