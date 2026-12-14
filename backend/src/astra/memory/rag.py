"""Document RAG service (Phase 2).

Planned implementation: ingest PDFs/notes, chunk, embed, retrieve with citations.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RagChunk:
    source: str
    text: str
    score: float = 0.0


class RagService:
    async def ingest_path(self, path: str) -> int:
        # Phase 2: parse + embed + store.
        return 0

    async def query(self, question: str, limit: int = 5) -> list[RagChunk]:
        return []
