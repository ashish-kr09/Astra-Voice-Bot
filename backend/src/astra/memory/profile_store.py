"""Durable structured facts about the user."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiosqlite


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class ProfileFact:
    key: str
    value: str
    confidence: float = 1.0
    source: str = "user"
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "confidence": self.confidence,
            "source": self.source,
            "updated_at": self.updated_at,
        }


class ProfileStore:
    """SQLite-backed key/value profile with provenance and confidence."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS profile (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 1.0,
                    source TEXT NOT NULL DEFAULT 'user',
                    updated_at TEXT NOT NULL
                )
                """
            )
            cursor = await db.execute("PRAGMA table_info(profile)")
            columns = {str(row[1]) for row in await cursor.fetchall()}
            if "confidence" not in columns:
                await db.execute(
                    "ALTER TABLE profile ADD COLUMN confidence REAL NOT NULL DEFAULT 1.0"
                )
            if "source" not in columns:
                await db.execute(
                    "ALTER TABLE profile ADD COLUMN source TEXT NOT NULL DEFAULT 'user'"
                )
            await db.commit()

    async def set(
        self,
        key: str,
        value: str,
        updated_at: str | None = None,
        *,
        confidence: float = 1.0,
        source: str = "user",
    ) -> None:
        clean_key = key.strip().lower()
        if not clean_key:
            raise ValueError("profile key must not be empty")
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO profile(key, value, confidence, source, updated_at)"
                " VALUES(?, ?, ?, ?, ?)"
                " ON CONFLICT(key) DO UPDATE SET"
                " value=excluded.value, confidence=excluded.confidence,"
                " source=excluded.source, updated_at=excluded.updated_at",
                (
                    clean_key,
                    value,
                    max(0.0, min(1.0, confidence)),
                    source,
                    updated_at or _utc_now(),
                ),
            )
            await db.commit()

    @staticmethod
    def _row_to_fact(row: Any) -> ProfileFact:
        return ProfileFact(
            key=str(row[0]),
            value=str(row[1]),
            confidence=float(row[2]),
            source=str(row[3]),
            updated_at=str(row[4]),
        )

    async def get(self, key: str) -> str | None:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT key, value, confidence, source, updated_at FROM profile WHERE key = ?",
                (key.strip().lower(),),
            )
            row = await cursor.fetchone()
        return str(row[1]) if row else None

    async def get_fact(self, key: str) -> ProfileFact | None:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT key, value, confidence, source, updated_at FROM profile WHERE key = ?",
                (key.strip().lower(),),
            )
            row = await cursor.fetchone()
        return self._row_to_fact(row) if row else None

    async def all_facts(self) -> list[ProfileFact]:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT key, value, confidence, source, updated_at FROM profile ORDER BY key"
            )
            rows = await cursor.fetchall()
        return [self._row_to_fact(row) for row in rows]

    async def all(self) -> dict[str, str]:
        return {fact.key: fact.value for fact in await self.all_facts()}

    async def search(self, query: str, limit: int = 20) -> list[ProfileFact]:
        if not query.strip() or limit <= 0:
            return []
        term = f"%{query.strip().lower()}%"
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT key, value, confidence, source, updated_at FROM profile"
                " WHERE LOWER(key) LIKE ? OR LOWER(value) LIKE ? ORDER BY key LIMIT ?",
                (term, term, limit),
            )
            rows = await cursor.fetchall()
        return [self._row_to_fact(row) for row in rows]

    async def delete(self, key: str) -> bool:
        await self.init()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM profile WHERE key = ?", (key.strip().lower(),))
            await db.commit()
            return cursor.rowcount > 0
