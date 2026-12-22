from __future__ import annotations

from pathlib import Path

import aiosqlite

from astra.memory.profile_store import ProfileStore


async def test_profile_crud_and_search(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path / "profile.db")
    await store.set("name", "Ashish", confidence=0.9, source="conversation")

    assert await store.get("name") == "Ashish"
    fact = await store.get_fact("name")
    assert fact is not None
    assert fact.confidence == 0.9
    assert fact.source == "conversation"

    await store.set("name", "A. Kumar")
    assert await store.get("name") == "A. Kumar"
    assert len(await store.search("kumar")) == 1
    assert await store.all() == {"name": "A. Kumar"}

    assert await store.delete("name") is True
    assert await store.get("name") is None


async def test_profile_migrates_legacy_schema(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            "CREATE TABLE profile (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        await db.execute(
            "INSERT INTO profile(key, value, updated_at) VALUES (?, ?, ?)",
            ("timezone", "Asia/Kolkata", "2026-01-01T00:00:00+00:00"),
        )
        await db.commit()

    store = ProfileStore(db_path)
    await store.init()
    fact = await store.get_fact("timezone")

    assert fact is not None
    assert fact.value == "Asia/Kolkata"
    assert fact.confidence == 1.0
    assert fact.source == "user"


async def test_profile_rejects_empty_key(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path / "profile.db")
    try:
        await store.set("  ", "value")
    except ValueError:
        pass
    else:
        raise AssertionError("empty profile key should be rejected")
