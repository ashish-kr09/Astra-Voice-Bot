from __future__ import annotations

import json
from typing import Any

import httpx

from astra.llm.types import LLMResponse, Message, ToolCall, ToolSpec


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str, default_model: str, timeout_seconds: float = 60.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._default_model = default_model
        self._timeout = timeout_seconds

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        # Ollama chat API. Tool calling support varies by model; we pass tools when provided.
        payload: dict[str, Any] = {
            "model": model or self._default_model,
            "stream": False,
            "messages": [self._to_ollama_message(m) for m in messages],
            "options": {"temperature": temperature, "num_predict": max_tokens},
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

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self._base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()

        message = data.get("message", {})
        content = message.get("content")
        tool_calls: list[ToolCall] = []
        for i, tc in enumerate(message.get("tool_calls") or []):
            fn = tc.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"_raw": args}
            tool_calls.append(
                ToolCall(
                    id=tc.get("id") or f"ollama_call_{i}",
                    name=fn.get("name") or "",
                    arguments=args,
                )
            )

        input_tokens = data.get("prompt_eval_count")
        output_tokens = data.get("eval_count")
        total = (
            input_tokens + output_tokens
            if isinstance(input_tokens, int) and isinstance(output_tokens, int)
            else None
        )
        return LLMResponse(
            text=content.strip() if isinstance(content, str) and content.strip() else None,
            tool_calls=tool_calls,
            model=data.get("model"),
            raw=data,
            input_tokens=input_tokens if isinstance(input_tokens, int) else None,
            output_tokens=output_tokens if isinstance(output_tokens, int) else None,
            total_tokens=total,
        )

    def _to_ollama_message(self, msg: Message) -> dict[str, Any]:
        if msg.role == "tool":
            return {
                "role": "tool",
                "content": msg.content or "",
                "name": msg.name or "",
            }
        if msg.role == "assistant" and msg.tool_calls:
            return {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": tc.arguments},
                    }
                    for tc in msg.tool_calls
                ],
            }
        return {"role": msg.role, "content": msg.content or ""}
