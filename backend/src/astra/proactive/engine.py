"""Proactive engine (Phase 5).

Responsibilities: scheduler and triggers (morning briefing, reminders, calendar alerts).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Trigger:
    name: str
    when: datetime
    payload: dict[str, str]


class ProactiveEngine:
    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None
