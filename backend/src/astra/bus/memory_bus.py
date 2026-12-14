from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from astra.bus.events import Event


class MemoryBus:
    """In-process asyncio event bus. Good for local dev and tests."""

    def __init__(self) -> None:
        self._subscribers: list[tuple[str | None, asyncio.Queue[Event | None]]] = []
        self._closed = False
        self._lock = asyncio.Lock()

    async def publish(self, event: Event) -> None:
        if self._closed:
            return
        async with self._lock:
            targets = list(self._subscribers)
        for event_type, queue in targets:
            if (
                event_type is None
                or event_type == event.type
                or (event_type.endswith(".*") and event.type.startswith(event_type[:-1]))
            ):
                await queue.put(event)

    def subscribe(self, event_type: str | None = None) -> AsyncIterator[Event]:
        queue: asyncio.Queue[Event | None] = asyncio.Queue()
        self._subscribers.append((event_type, queue))

        async def _iter() -> AsyncIterator[Event]:
            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    yield item
            finally:
                try:
                    self._subscribers.remove((event_type, queue))
                except ValueError:
                    pass

        return _iter()

    async def close(self) -> None:
        self._closed = True
        async with self._lock:
            subs = list(self._subscribers)
            self._subscribers.clear()
        for _, queue in subs:
            await queue.put(None)
