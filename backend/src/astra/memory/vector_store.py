"""SQLite-backed vector memory for durable recall."""

from __future__ import annotations

import json
from array import array
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import aiosqlite

from astra.memory.embeddings import Embedder, cosine_similarity


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _encode(vector: list[float]) -> bytes:
    return array("f", vector).tobytes()


def _decode(blob: bytes) -> list[float]:
    values = array("f")
    values.frombytes(blob)
    return list(values)


@dataclass
class MemoryItem:
    id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    source: str = "conversation"
    created_at: str = ""
    score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "metadata": self.metadata,
            "source": self.source,
            "created_at": self.created_at,
            "score": round(self.score, 6),
        }


class VectorMemoryStore:
    """Persist text embeddings and retrieve them by cosine similarity."""

    def __init__(self, db_path: Path, embedder: Embedder) -> None:
        self.db_path = db_path
        self.embedder = embedder
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_items (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    metadata TEXT NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_memory_items_source ON memory_items(source)"
            )
            await db.commit()

    async def add(self, item: MemoryItem) -> None:
        await self.add_many([item])

    async def add_many(self, items: list[MemoryItem]) -> None:
        if not items:
            return
        await self.init()
        vectors = await self.embedder.embed([item.text for item in items])
        now = _utc_now()
        rows = [
            (
                item.id,
                item.text,
                _encode(vector),
                json.dumps(item.metadata, ensure_ascii=False, default=str),
                item.source,
                item.created_at or now,
            )
            for item, vector in zip(items, vectors, strict=False)
        ]
        async with aiosqlite.connect(self.db_path) as db:
            await db.executemany(
                """
                INSERT INTO memory_items(id, text, embedding, metadata, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    text=excluded.text,
                    embedding=excluded.embedding,
                    metadata=excluded.metadata,
                    source=excluded.source,
                    created_at=excluded.created_at
                """,
                rows,
            )
            await db.commit()

    @staticmethod
    def _row_to_item(row: Any, score: float = 0.0) -> MemoryItem:
        return MemoryItem(
            id=str(row[0]),
            text=str(row[1]),
            metadata=json.loads(str(row[3])),
            source=str(row[4]),
            created_at=str(row[5]),
            score=score,
        )

    def _source_filter(
        self, source: str | None, source_prefix: str | None
    ) -> tuple[str, list[str]]:
        if source is not None:
            return " AND source = ?", [source]
        if source_prefix is not None:
            return " AND source LIKE ?", [f"{source_prefix}%"]
        return "", []

    async def search(
        self,
        query: str,
        limit: int = 5,
        *,
        source: str | None = None,
        source_prefix: str | None = None,
    ) -> list[MemoryItem]:
        if limit <= 0 or not query.strip():
            return []
        await self.init()
        query_vector = await self.embedder.embed_one(query)
        clause, params = self._source_filter(source, source_prefix)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, text, embedding, metadata, source, created_at FROM memory_items"
                f" WHERE 1=1{clause}",
                params,
            )
            rows = await cursor.fetchall()

        scored: list[tuple[float, Any]] = []
        for row in rows:
            score = cosine_similarity(query_vector, _decode(bytes(row[2])))
            if score > 0.0:
                scored.append((score, row))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [self._row_to_item(row, score) for score, row in scored[:limit]]

    async def list_items(
        self,
        limit: int = 100,
        *,
        source: str | None = None,
        source_prefix: str | None = None,
    ) -> list[MemoryItem]:
        await self.init()
        clause, params = self._source_filter(source, source_prefix)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, text, embedding, metadata, source, created_at FROM memory_items"
                f" WHERE 1=1{clause} ORDER BY created_at DESC LIMIT ?",
                [*params, max(0, limit)],
            )
            rows = await cursor.fetchall()
        return [self._row_to_item(row) for row in rows]

    async def get(self, item_id: str) -> MemoryItem | None:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT id, text, embedding, metadata, source, created_at FROM memory_items"
                " WHERE id = ?",
                (item_id,),
            )
            row = await cursor.fetchone()
        return self._row_to_item(row) if row else None

    async def exists(self, item_id: str) -> bool:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT 1 FROM memory_items WHERE id = ?", (item_id,))
            return await cursor.fetchone() is not None

    async def delete(self, item_id: str) -> bool:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM memory_items WHERE id = ?", (item_id,))
            await db.commit()
            return cursor.rowcount > 0

    async def clear_source(self, source: str) -> int:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM memory_items WHERE source = ?", (source,))
            await db.commit()
            return max(0, cursor.rowcount)

    async def count(self, *, source: str | None = None) -> int:
        await self.init()
        clause, params = self._source_filter(source, None)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                f"SELECT COUNT(*) FROM memory_items WHERE 1=1{clause}", params
            )
            row = await cursor.fetchone()
        return int(row[0]) if row else 0

    async def sources(self) -> list[str]:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT DISTINCT source FROM memory_items ORDER BY source")
            rows = await cursor.fetchall()
        return [str(row[0]) for row in rows]

    async def prune_stale(self, max_age_days: int, *, source: str | None = None) -> int:
        await self.init()
        cutoff = datetime.now(UTC) - timedelta(days=max(1, max_age_days))
        clause, params = self._source_filter(source, None)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                f"SELECT id, created_at FROM memory_items WHERE 1=1{clause}", params
            )
            rows = await cursor.fetchall()
            stale_ids: list[str] = []
            for item_id, created_at in rows:
                try:
                    parsed = datetime.fromisoformat(str(created_at))
                except ValueError:
                    stale_ids.append(str(item_id))
                    continue
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=UTC)
                if parsed < cutoff:
                    stale_ids.append(str(item_id))
            for item_id in stale_ids:
                await db.execute("DELETE FROM memory_items WHERE id = ?", (item_id,))
            await db.commit()
            return len(stale_ids)
