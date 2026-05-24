from app.rag.chunking import TextChunker


def test_chunker_preserves_short_text() -> None:
    assert TextChunker(chunk_size=20).split("hello world") == ["hello world"]


def test_chunker_overlaps_long_text() -> None:
    chunks = TextChunker(chunk_size=10, overlap=2).split("abcdefghijklmnopqrstuvwxyz")
    assert len(chunks) > 1
    assert chunks[0][-2:] == chunks[1][:2]
