from __future__ import annotations

import logging

from anthropic import AuthenticationError

from astra.llm.base import LLMProvider
from astra.llm.types import LLMAuthError, LLMConfigError, LLMResponse, Message, ToolSpec

log = logging.getLogger(__name__)

_AUTH_ERRORS = (AuthenticationError, LLMAuthError, LLMConfigError)


class FallbackProvider:
    """Retry with a secondary provider when the primary fails authentication/config."""

    name = "fallback"

    def __init__(self, primary: LLMProvider, fallback: LLMProvider) -> None:
        self.primary = primary
        self.fallback = fallback

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        try:
            return await self.primary.complete(
                messages,
                tools,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except _AUTH_ERRORS as exc:
            log.warning(
                "primary_provider_auth_failed",
                extra={
                    "primary": self.primary.name,
                    "fallback": self.fallback.name,
                    "error": str(exc),
                },
            )
            return await self.fallback.complete(
                messages,
                tools,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
