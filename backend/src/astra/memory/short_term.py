from __future__ import annotations

from collections import defaultdict, deque

from astra.llm.types import Message


class ShortTermMemory:
    """Per-session conversation buffer. Keeps the last N messages."""

    def __init__(self, max_messages: int = 40) -> None:
        self.max_messages = max_messages
        self._sessions: dict[str, deque[Message]] = defaultdict(
            lambda: deque(maxlen=self.max_messages)
        )

    def add(self, session_id: str, message: Message) -> None:
        self._sessions[session_id].append(message)

    def get(self, session_id: str) -> list[Message]:
        return list(self._sessions.get(session_id, []))

    def clear(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def sessions(self) -> list[str]:
        return list(self._sessions.keys())
