from __future__ import annotations

import json as json_module
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from anthropic import AuthenticationError

from astra.config import Settings
from astra.llm.anthropic_provider import AnthropicProvider
from astra.llm.fallback import FallbackProvider
from astra.llm.openai_compatible_provider import OpenAICompatibleProvider
from astra.llm.types import LLMConfigError, LLMResponse, Message, ToolCall, ToolSpec


def test_anthropic_key_alias_and_quote_cleaning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", '"sk-ant-from-standard-env"  ')
    monkeypatch.delenv("ASTRA_ANTHROPIC_API_KEY", raising=False)
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra")
    assert settings.anthropic_api_key == "sk-ant-from-standard-env"

    monkeypatch.setenv("ASTRA_ANTHROPIC_API_KEY", "'sk-ant-from-astra-env'")
    assert Settings(ASTRA_DATA_DIR=tmp_path / ".astra").anthropic_api_key == "sk-ant-from-astra-env"


@pytest.mark.asyncio
async def test_anthropic_provider_rejects_missing_or_foreign_key() -> None:
    missing = AnthropicProvider("", "claude-test")
    with pytest.raises(LLMConfigError, match="No Anthropic API key"):
        await missing.complete([Message(role="user", content="hi")])

    foreign = AnthropicProvider("sk-or-other-provider-key", "claude-test")
    with pytest.raises(LLMConfigError, match="does not look like an Anthropic key"):
        await foreign.complete([Message(role="user", content="hi")])

    gateway = AnthropicProvider(
        "custom-key", "claude-test", base_url="https://gateway.example.com/"
    )
    assert gateway._base_url == "https://gateway.example.com"


@pytest.mark.asyncio
async def test_openai_compatible_provider_parses_tools_and_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, timeout: float) -> None:
            self.timeout = timeout

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, url: str, json: dict[str, Any], headers: dict[str, str]):
            captured.update({"url": url, "json": json, "headers": headers})
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "model": "gpt-test",
                    "choices": [
                        {
                            "message": {
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call-1",
                                        "type": "function",
                                        "function": {
                                            "name": "get_time",
                                            "arguments": json_module.dumps({"timezone": "UTC"}),
                                        },
                                    }
                                ],
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 9, "completion_tokens": 3, "total_tokens": 12},
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    provider = OpenAICompatibleProvider(
        "https://openrouter.ai/api/v1", "sk-or-test", "openai/gpt-4o-mini"
    )
    result = await provider.complete(
        [Message(role="user", content="what time is it?")],
        tools=[ToolSpec("get_time", "Get time", {"type": "object", "properties": {}})],
        max_tokens=128,
    )

    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer sk-or-test"
    assert captured["json"]["tools"][0]["function"]["name"] == "get_time"
    assert result.tool_calls == [
        ToolCall(id="call-1", name="get_time", arguments={"timezone": "UTC"})
    ]
    assert result.input_tokens == 9
    assert result.output_tokens == 3
    assert result.total_tokens == 12


@pytest.mark.asyncio
async def test_openai_compatible_provider_raises_auth_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeClient:
        def __init__(self, timeout: float) -> None:
            pass

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, url: str, json: dict[str, Any], headers: dict[str, str]):
            return SimpleNamespace(status_code=401, text="Invalid API key")

    from astra.llm.types import LLMAuthError

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    provider = OpenAICompatibleProvider("https://api.example.com/v1", "bad", "model")
    with pytest.raises(LLMAuthError, match="rejected the API key"):
        await provider.complete([Message(role="user", content="hi")])


@pytest.mark.asyncio
async def test_fallback_provider_retries_on_auth_error() -> None:
    response = SimpleNamespace(
        status_code=401,
        headers={},
        request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
        json=lambda: {},
    )

    class RejectingProvider:
        name = "anthropic"

        async def complete(
            self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024
        ):
            raise AuthenticationError("Invalid bearer token", response=response, body=None)

    class WorkingProvider:
        name = "ollama"

        async def complete(
            self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024
        ):
            return LLMResponse(text="Fallback works", model="llama3.2")

    provider = FallbackProvider(RejectingProvider(), WorkingProvider())  # type: ignore[arg-type]
    result = await provider.complete([Message(role="user", content="hi")])
    assert result.text == "Fallback works"
