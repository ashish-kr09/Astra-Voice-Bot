from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from astra.bus.events import Event


class EventBus(Protocol):
    async def publish(self, event: Event) -> None: ...

    def subscribe(self, event_type: str | None = None) -> AsyncIterator[Event]: ...

    async def close(self) -> None: ...
