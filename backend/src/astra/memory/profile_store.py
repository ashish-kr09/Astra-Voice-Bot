"""Structured profile store (Phase 2).

Planned implementation: SQLite/Postgres store for user profile, preferences, and
durable facts. This stub provides a safe no-op interface for Phase 1.
"""

from __future__ import annotations

from pathlib import Path

import aiosqlite


class ProfileStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS profile (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            await db.commit()

    async def set(self, key: str, value: str, updated_at: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO profile(key, value, updated_at) VALUES(?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (key, value, updated_at),
            )
            await db.commit()

    async def get(self, key: str) -> str | None:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT value FROM profile WHERE key = ?", (key,))
            row = await cur.fetchone()
            return str(row[0]) if row else None

    async def all(self) -> dict[str, str]:
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT key, value FROM profile")
            rows = await cur.fetchall()
            return {str(k): str(v) for k, v in rows}
