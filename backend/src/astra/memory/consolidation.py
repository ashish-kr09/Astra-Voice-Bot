"""Nightly memory consolidation job (Phase 2).

Planned: summarize recent conversations, dedupe facts, promote stable preferences
into the profile store, and prune stale vector entries.
"""

from __future__ import annotations


class MemoryConsolidator:
    async def run(self) -> dict[str, int]:
        return {"summarized": 0, "deduped": 0, "promoted": 0}
