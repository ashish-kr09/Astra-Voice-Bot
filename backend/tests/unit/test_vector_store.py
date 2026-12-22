from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from astra.memory.embeddings import LocalHashEmbedder
from astra.memory.vector_store import MemoryItem, VectorMemoryStore


def _store(path: Path) -> VectorMemoryStore:
    return VectorMemoryStore(path, LocalHashEmbedder(dimension=128))


async def test_add_search_delete_and_persistence(tmp_path: Path) -> None:
    store = _store(tmp_path / "memory.db")
    await store.add(
        MemoryItem(
            id="tea",
            text="Ashish likes masala chai in the morning",
            source="conversation",
        )
    )
    await store.add(
        MemoryItem(
            id="code",
            text="The deployment uses FastAPI and Vite",
            source="conversation",
        )
    )

    results = await store.search("masala chai", limit=5)
    assert results[0].id == "tea"
    assert results[0].score > 0.0
    assert await store.count() == 2
    assert await store.exists("tea")

    assert await store.delete("tea") is True
    assert await store.exists("tea") is False

    reloaded = _store(tmp_path / "memory.db")
    remaining = await reloaded.list_items()
    assert [item.id for item in remaining] == ["code"]


async def test_source_filters_and_clear_source(tmp_path: Path) -> None:
    store = _store(tmp_path / "memory.db")
    await store.add_many(
        [
            MemoryItem(id="c1", text="user asked about reminders", source="conversation"),
            MemoryItem(id="d1", text="project notes about reminders", source="rag:notes.md"),
        ]
    )

    conversation = await store.search("reminders", limit=5, source="conversation")
    assert [item.id for item in conversation] == ["c1"]

    documents = await store.search("reminders", limit=5, source_prefix="rag:")
    assert [item.id for item in documents] == ["d1"]

    assert await store.clear_source("rag:notes.md") == 1
    assert await store.count() == 1
    assert await store.sources() == ["conversation"]


async def test_prune_stale_removes_old_conversation_vectors(tmp_path: Path) -> None:
    store = _store(tmp_path / "memory.db")
    old = (datetime.now(UTC) - timedelta(days=100)).isoformat()
    await store.add_many(
        [
            MemoryItem(
                id="old", text="an old conversation detail", source="conversation", created_at=old
            ),
            MemoryItem(id="new", text="a recent conversation detail", source="conversation"),
            MemoryItem(id="doc", text="an old document chunk", source="rag:old.md", created_at=old),
        ]
    )

    assert await store.prune_stale(30, source="conversation") == 1
    assert await store.exists("old") is False
    assert await store.exists("new") is True
    assert await store.exists("doc") is True
