from __future__ import annotations


class TextChunker:
    def __init__(self, *, chunk_size: int = 1200, overlap: int = 160) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap

    def split(self, text: str) -> list[str]:
        clean = " ".join(text.split())
        if len(clean) <= self.chunk_size:
            return [clean]
        chunks: list[str] = []
        start = 0
        while start < len(clean):
            end = min(start + self.chunk_size, len(clean))
            chunks.append(clean[start:end])
            if end == len(clean):
                break
            start = max(0, end - self.overlap)
        return chunks
