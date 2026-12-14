from __future__ import annotations

from astra.llm.types import Message
from astra.memory.short_term import ShortTermMemory


def test_short_term_memory_buffer() -> None:
    mem = ShortTermMemory(max_messages=3)
    mem.add("s1", Message(role="user", content="a"))
    mem.add("s1", Message(role="assistant", content="b"))
    mem.add("s1", Message(role="user", content="c"))
    mem.add("s1", Message(role="assistant", content="d"))
    msgs = mem.get("s1")
    assert [m.content for m in msgs] == ["b", "c", "d"]
    mem.clear("s1")
    assert mem.get("s1") == []
