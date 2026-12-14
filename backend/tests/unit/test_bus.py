from __future__ import annotations

import asyncio

import pytest

from astra.bus.events import Event
from astra.bus.memory_bus import MemoryBus


@pytest.mark.asyncio
async def test_memory_bus_publish_subscribe() -> None:
    bus = MemoryBus()
    sub = bus.subscribe("test.event")

    async def recv() -> Event:
        async for item in sub:
            return item
        raise RuntimeError("no event")

    task = asyncio.create_task(recv())
    await bus.publish(Event(type="test.event", source="test", payload={"x": 1}))
    event = await asyncio.wait_for(task, timeout=1.0)
    assert event.type == "test.event"
    assert event.payload["x"] == 1
    await bus.close()


@pytest.mark.asyncio
async def test_memory_bus_wildcard() -> None:
    bus = MemoryBus()
    sub = bus.subscribe("brain.*")

    async def recv() -> Event:
        async for item in sub:
            return item
        raise RuntimeError("no event")

    task = asyncio.create_task(recv())
    await bus.publish(Event(type="brain.response", source="brain", payload={"ok": True}))
    event = await asyncio.wait_for(task, timeout=1.0)
    assert event.type == "brain.response"
    await bus.close()
