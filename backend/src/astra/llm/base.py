from __future__ import annotations

from typing import Protocol

from astra.llm.types import LLMResponse, Message, ToolSpec


class LLMProvider(Protocol):
    name: str

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> LLMResponse: ...
