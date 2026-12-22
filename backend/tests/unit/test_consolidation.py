from __future__ import annotations

from pathlib import Path

from astra.memory.consolidation import MemoryConsolidator
from astra.memory.embeddings import LocalHashEmbedder
from astra.memory.profile_store import ProfileStore
from astra.memory.short_term import ShortTermMemory
from astra.memory.vector_store import VectorMemoryStore


async def test_consolidation_extracts_facts_and_stores_memory(tmp_path: Path) -> None:
    memory = ShortTermMemory()
    store = VectorMemoryStore(tmp_path / "memory.db", LocalHashEmbedder(dimension=128))
    profile = ProfileStore(tmp_path / "memory.db")
    consolidator = MemoryConsolidator(memory, store, profile)

    result = await consolidator.consolidate_turn(
        "s1",
        "My name is Ashish and I like masala chai. Remember that my timezone is Asia/Kolkata.",
        "Got it.",
    )

    assert result["stored"] == 1
    assert result["promoted"] >= 2
    assert await profile.get("name") == "Ashish"
    assert await profile.get("preference:masala_chai") == "masala chai"
    assert (
        await profile.get("remembered:my_timezone_is_asia_kolkata") == "my timezone is Asia/Kolkata"
    )

    matches = await store.search("What tea does Ashish like?", limit=3)
    assert matches
    assert "masala chai" in matches[0].text.lower()

    # Duplicate turn should not create another memory row.
    result2 = await consolidator.consolidate_turn(
        "s1",
        "My name is Ashish and I like masala chai. Remember that my timezone is Asia/Kolkata.",
        "Got it.",
    )
    assert result2["stored"] == 0
    assert await store.count(source="conversation") == 1
