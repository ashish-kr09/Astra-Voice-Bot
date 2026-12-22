from __future__ import annotations

import inspect
import logging
from typing import Any

from anthropic import AsyncAnthropic

from astra.llm.types import LLMConfigError, LLMResponse, Message, ToolCall, ToolSpec

log = logging.getLogger(__name__)


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self,
        api_key: str,
        default_model: str,
        timeout_seconds: float = 60.0,
        base_url: str | None = None,
    ) -> None:
        self._api_key = api_key.strip().strip('"').strip("'").strip()
        self._base_url = base_url.rstrip("/") if base_url else ""
        options: dict[str, Any] = {
            "api_key": self._api_key or "missing",
            "timeout": timeout_seconds,
        }
        if self._base_url:
            options["base_url"] = self._base_url
        self._client = AsyncAnthropic(**options)
        self._default_model = default_model
        # Anthropic SDK 2.x (and some models/endpoints) no longer expose a
        # `temperature` parameter on messages.create(). Only forward it when
        # the installed client actually supports it.
        try:
            self._supports_temperature = (
                "temperature" in inspect.signature(self._client.messages.create).parameters
            )
        except (TypeError, ValueError):
            self._supports_temperature = False

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        if not self._api_key:
            raise LLMConfigError(
                "No Anthropic API key is configured. Set ASTRA_ANTHROPIC_API_KEY (or "
                "ANTHROPIC_API_KEY) to a valid sk-ant-... key in your environment / Vercel "
                "project settings and redeploy. Alternatively set "
                "ASTRA_LLM_PROVIDER=openai-compatible with ASTRA_OPENAI_BASE_URL, "
                "ASTRA_OPENAI_API_KEY, and ASTRA_OPENAI_MODEL, or use "
                "ASTRA_LLM_PROVIDER=ollama for a local model."
            )
        if not self._base_url and not self._api_key.startswith("sk-ant-"):
            raise LLMConfigError(
                "ASTRA_ANTHROPIC_API_KEY does not look like an Anthropic key (expected "
                "sk-ant-...). If this key belongs to another provider (OpenRouter, Gemini, "
                "Groq, etc.), set ASTRA_LLM_PROVIDER=openai-compatible with "
                "ASTRA_OPENAI_BASE_URL / ASTRA_OPENAI_API_KEY / ASTRA_OPENAI_MODEL, or set "
                "ASTRA_ANTHROPIC_BASE_URL if using an Anthropic-compatible gateway."
            )

        system_parts: list[str] = []
        converted: list[dict[str, Any]] = []
        for msg in messages:
            if msg.role == "system":
                if msg.content:
                    system_parts.append(msg.content)
                continue
            if msg.role == "user":
                converted.append({"role": "user", "content": msg.content or ""})
                continue
            if msg.role == "assistant":
                content: list[dict[str, Any]] = []
                if msg.content:
                    content.append({"type": "text", "text": msg.content})
                for tc in msg.tool_calls:
                    content.append(
                        {
                            "type": "tool_use",
                            "id": tc.id,
                            "name": tc.name,
                            "input": tc.arguments,
                        }
                    )
                converted.append({"role": "assistant", "content": content or msg.content or ""})
                continue
            if msg.role == "tool":
                converted.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": msg.tool_call_id or "",
                                "content": msg.content or "",
                            }
                        ],
                    }
                )

        kwargs: dict[str, Any] = {
            "model": model or self._default_model,
            "max_tokens": max_tokens,
            "messages": converted,
        }
        if self._supports_temperature:
            kwargs["temperature"] = temperature
        elif abs(temperature - 0.2) > 1e-6:
            log.warning("temperature_not_supported", extra={"temperature": temperature})
        if system_parts:
            kwargs["system"] = "\n\n".join(system_parts)
        if tools:
            kwargs["tools"] = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.parameters,
                }
                for t in tools
            ]

        resp = await self._client.messages.create(**kwargs)

        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in resp.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                args = block.input if isinstance(block.input, dict) else {}
                tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=args))

        usage = getattr(resp, "usage", None)
        input_tokens = getattr(usage, "input_tokens", None)
        output_tokens = getattr(usage, "output_tokens", None)
        total = (
            input_tokens + output_tokens
            if isinstance(input_tokens, int) and isinstance(output_tokens, int)
            else None
        )
        return LLMResponse(
            text="\n".join(text_parts).strip() or None,
            tool_calls=tool_calls,
            model=resp.model,
            raw=resp,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total,
        )
