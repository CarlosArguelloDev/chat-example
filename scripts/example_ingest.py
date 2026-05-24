from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from uuid import UUID

from app.core.database import AsyncSessionFactory
from app.rag.pipeline import RagPipeline
from app.repositories.documents import DocumentRepository
from app.services.llm import build_ai_provider


async def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a text file into pgvector RAG storage.")
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--file", required=True)
    parser.add_argument("--source", required=True)
    args = parser.parse_args()

    content = Path(args.file).read_text(encoding="utf-8")
    async with AsyncSessionFactory() as session:
        pipeline = RagPipeline(DocumentRepository(session), build_ai_provider())
        document, chunks = await pipeline.ingest(
            user_id=UUID(args.user_id),
            source=args.source,
            title=Path(args.file).name,
            content=content,
            metadata={"ingested_by": "scripts/example_ingest.py"},
        )
        await session.commit()
        print({"document_id": str(document.id), "chunks_created": chunks})


if __name__ == "__main__":
    asyncio.run(main())
