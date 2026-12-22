"""Turn-level memory consolidation: durable recall and stable profile facts."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from astra.memory.profile_store import ProfileStore
from astra.memory.short_term import ShortTermMemory
from astra.memory.vector_store import MemoryItem, VectorMemoryStore

_REMEMBER_RE = re.compile(
    r"\b(?:remember that|remember|note that|keep in mind)\s+(.+?)[.!?]?\s*$",
    re.IGNORECASE,
)
_NAME_RE = re.compile(r"\b(?i:my name is)\s+([A-Z][\w'-]*(?:\s+[A-Z][\w'-]*){0,2})\b")
_PREFERENCE_RE = re.compile(
    r"\bi\s+(?:really\s+)?(?:like|love|prefer|enjoy)\s+(.+?)(?=\s+(?:and\s+remember|but\b|because\b)|[.!?]|$)",
    re.IGNORECASE,
)
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_SKIP_MESSAGES = {
    "hello",
    "hi",
    "hey",
    "thanks",
    "thank you",
    "ok",
    "okay",
    "yes",
    "no",
    "confirm",
}


def _slug(value: str, max_length: int = 48) -> str:
    slug = _SLUG_RE.sub("_", value.lower()).strip("_")
    return slug[:max_length].rstrip("_") or "fact"


class MemoryConsolidator:
    """Promote useful conversation content into long-term memory and the profile."""

    def __init__(
        self,
        memory: ShortTermMemory,
        store: VectorMemoryStore,
        profile: ProfileStore,
        *,
        enabled: bool = True,
        max_age_days: int = 90,
    ) -> None:
        self.memory = memory
        self.store = store
        self.profile = profile
        self.enabled = enabled
        self.max_age_days = max_age_days

    @staticmethod
    def _clean_fragment(value: str) -> str:
        return value.strip().strip(' .!?"')

    @classmethod
    def extract_facts(cls, text: str) -> list[tuple[str, str]]:
        """Extract explicit, high-confidence facts from a user utterance."""

        facts: list[tuple[str, str]] = []
        name_match = _NAME_RE.search(text)
        if name_match:
            facts.append(("name", cls._clean_fragment(name_match.group(1))))

        remember_match = _REMEMBER_RE.search(text)
        if remember_match:
            fact = cls._clean_fragment(remember_match.group(1))
            if fact and "my name is" not in fact.lower():
                facts.append((f"remembered:{_slug(fact)}", fact))

        preference_match = _PREFERENCE_RE.search(text)
        if preference_match:
            preference = cls._clean_fragment(preference_match.group(1))
            if preference:
                facts.append((f"preference:{_slug(preference)}", preference))
        return facts

    @staticmethod
    def _worth_storing(text: str) -> bool:
        clean = text.strip()
        if len(clean) < 8:
            return False
        if clean.lower() in _SKIP_MESSAGES:
            return False
        if clean.lower().startswith("confirm "):
            return False
        return True

    @staticmethod
    def _item_id(session_id: str, text: str) -> str:
        digest = hashlib.sha256(f"{session_id}\n{text}".encode()).hexdigest()
        return f"conv-{digest}"

    async def consolidate_turn(
        self,
        session_id: str,
        user_text: str,
        assistant_text: str = "",
    ) -> dict[str, int]:
        counts = {"stored": 0, "promoted": 0, "deduplicated": 0, "pruned": 0}
        if not self.enabled or not user_text.strip():
            return counts

        await self.store.init()
        await self.profile.init()

        if self._worth_storing(user_text):
            item_id = self._item_id(session_id, user_text.strip())
            if await self.store.exists(item_id):
                counts["deduplicated"] += 1
            else:
                await self.store.add(
                    MemoryItem(
                        id=item_id,
                        text=user_text.strip(),
                        metadata={"session_id": session_id, "role": "user"},
                        source="conversation",
                    )
                )
                counts["stored"] += 1

        for key, value in self.extract_facts(user_text):
            existing = await self.profile.get(key)
            if existing == value:
                counts["deduplicated"] += 1
                continue
            await self.profile.set(
                key,
                value,
                confidence=0.95,
                source="conversation",
            )
            counts["promoted"] += 1

        return counts

    async def run(self) -> dict[str, int]:
        """Consolidate every buffered session and prune stale conversation vectors."""

        totals = {"stored": 0, "promoted": 0, "deduplicated": 0, "pruned": 0}
        if not self.enabled:
            return totals

        for session_id in self.memory.sessions():
            for message in self.memory.get(session_id):
                if message.role != "user" or not message.content:
                    continue
                counts = await self.consolidate_turn(session_id, message.content)
                for key in totals:
                    totals[key] += counts[key]

        totals["pruned"] = await self.store.prune_stale(
            self.max_age_days,
            source="conversation",
        )
        return totals

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "max_age_days": self.max_age_days,
        }
