from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from astra.bus.events import Event

try:
    from redis import asyncio as aioredis
except Exception:  # pragma: no cover - optional dependency at runtime
    aioredis = None  # type: ignore[assignment]


class RedisBus:
    """Redis pub/sub adapter. Uses a single channel with typed event envelopes."""

    def __init__(self, url: str, channel: str = "astra.events") -> None:
        if aioredis is None:
            raise RuntimeError("redis package is required for RedisBus")
        self._url = url
        self._channel = channel
        self._redis = aioredis.from_url(url, decode_responses=True)
        self._closed = False

    async def publish(self, event: Event) -> None:
        if self._closed:
            return
        await self._redis.publish(self._channel, event.model_dump_json())

    def subscribe(self, event_type: str | None = None) -> AsyncIterator[Event]:
        pubsub = self._redis.pubsub()

        async def _iter() -> AsyncIterator[Event]:
            await pubsub.subscribe(self._channel)
            try:
                while not self._closed:
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                    if message is None:
                        await asyncio.sleep(0.01)
                        continue
                    data = message.get("data")
                    if not isinstance(data, str):
                        continue
                    event = Event.model_validate_json(data)
                    if (
                        event_type is None
                        or event_type == event.type
                        or (event_type.endswith(".*") and event.type.startswith(event_type[:-1]))
                    ):
                        yield event
            finally:
                await pubsub.unsubscribe(self._channel)
                await pubsub.close()

        return _iter()

    async def close(self) -> None:
        self._closed = True
        await self._redis.aclose()
