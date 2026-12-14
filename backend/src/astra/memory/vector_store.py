"""Vector memory store (Phase 2).

Planned implementation: ChromaDB/Qdrant adapter for semantic recall of facts,
preferences, and conversation summaries. Interface kept stable for the orchestrator.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class MemoryItem:
    id: str
    text: str
    metadata: dict[str, Any]


class VectorMemoryStore:
    def __init__(self, *_: Any, **__: Any) -> None:
        self._items: list[MemoryItem] = []

    async def add(self, item: MemoryItem) -> None:
        self._items.append(item)

    async def search(self, query: str, limit: int = 5) -> list[MemoryItem]:
        # Phase 2: replace with embedding search.
        q = query.lower()
        scored = [(i, i.text.lower().count(q) if q else 0) for i in self._items]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [i for i, _ in scored[:limit]]
