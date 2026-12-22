from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from astra.llm.types import (
    LLMAuthError,
    LLMConfigError,
    LLMResponse,
    Message,
    ToolCall,
    ToolSpec,
)

log = logging.getLogger(__name__)


class OpenAICompatibleProvider:
    """Provider for OpenAI-compatible chat-completions endpoints.

    Works with OpenAI, OpenRouter, Groq, Gemini's OpenAI compatibility layer,
    LM Studio, vLLM, and similar gateways using POST {base_url}/chat/completions.
    """

    name = "openai-compatible"

    def __init__(
        self,
        base_url: str,
        api_key: str,
        default_model: str,
        timeout_seconds: float = 60.0,
    ) -> None:
        self._base_url = base_url.strip().strip('"').strip("'").rstrip("/")
        self._api_key = api_key.strip().strip('"').strip("'").strip()
        self._default_model = default_model.strip()
        self._timeout = timeout_seconds

    def _to_message(self, msg: Message) -> dict[str, Any]:
        if msg.role == "tool":
            return {
                "role": "tool",
                "tool_call_id": msg.tool_call_id or "",
                "content": msg.content or "",
            }
        payload: dict[str, Any] = {"role": msg.role, "content": msg.content or ""}
        if msg.role == "assistant" and msg.tool_calls:
            payload["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.name,
                        "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                    },
                }
                for tc in msg.tool_calls
            ]
        return payload

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        chosen_model = model or self._default_model
        if not self._base_url or not chosen_model:
            raise LLMConfigError(
                "ASTRA_OPENAI_BASE_URL and ASTRA_OPENAI_MODEL are required when "
                "ASTRA_LLM_PROVIDER=openai-compatible (or when used as a fallback provider)."
            )

        payload: dict[str, Any] = {
            "model": chosen_model,
            "messages": [self._to_message(m) for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in tools
            ]

        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"openai-compatible request failed: {exc}") from exc

        if response.status_code in (401, 403):
            raise LLMAuthError(
                f"openai-compatible endpoint rejected the API key (HTTP {response.status_code}): "
                f"{response.text[:300]}"
            )
        if response.status_code >= 400:
            raise RuntimeError(
                f"openai-compatible endpoint returned HTTP {response.status_code}: "
                f"{response.text[:300]}"
            )

        try:
            data = response.json()
            choice = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError) as exc:
            raise RuntimeError(
                f"Unexpected openai-compatible response: {response.text[:300]}"
            ) from exc

        tool_calls: list[ToolCall] = []
        for raw in choice.get("tool_calls") or []:
            fn = raw.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    log.warning("invalid_tool_arguments", extra={"name": fn.get("name")})
                    args = {}
            if isinstance(args, dict):
                tool_calls.append(
                    ToolCall(
                        id=str(raw.get("id") or ""),
                        name=str(fn.get("name") or ""),
                        arguments=args,
                    )
                )

        usage = data.get("usage") or {}
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        total_tokens = usage.get("total_tokens")
        if (
            total_tokens is None
            and isinstance(input_tokens, int)
            and isinstance(output_tokens, int)
        ):
            total_tokens = input_tokens + output_tokens

        return LLMResponse(
            text=choice.get("content") or None,
            tool_calls=tool_calls,
            model=data.get("model") or chosen_model,
            raw=data,
            input_tokens=input_tokens if isinstance(input_tokens, int) else None,
            output_tokens=output_tokens if isinstance(output_tokens, int) else None,
            total_tokens=total_tokens if isinstance(total_tokens, int) else None,
        )
