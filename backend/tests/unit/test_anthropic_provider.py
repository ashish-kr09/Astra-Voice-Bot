from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from astra.llm import anthropic_provider
from astra.llm.types import Message


class _MessagesWithTemperature:
    def __init__(self, calls: list[dict[str, Any]]) -> None:
        self._calls = calls

    async def create(self, *, model, max_tokens, messages, temperature=0.2, **kwargs):
        self._calls.append(
            {
                "model": model,
                "max_tokens": max_tokens,
                "messages": messages,
                "temperature": temperature,
                **kwargs,
            }
        )
        return _fake_response()


class _MessagesWithoutTemperature:
    def __init__(self, calls: list[dict[str, Any]]) -> None:
        self._calls = calls

    async def create(self, *, model, max_tokens, messages, **kwargs):
        self._calls.append(
            {"model": model, "max_tokens": max_tokens, "messages": messages, **kwargs}
        )
        return _fake_response()


def _fake_response():
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Hello in Hindi: नमस्ते")],
        model="claude-test",
        usage=SimpleNamespace(input_tokens=11, output_tokens=4),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("messages_cls", "expect_temperature"),
    [
        (_MessagesWithTemperature, True),
        (_MessagesWithoutTemperature, False),
    ],
)
async def test_anthropic_provider_handles_sdk_signatures(
    monkeypatch: pytest.MonkeyPatch,
    messages_cls: type,
    expect_temperature: bool,
) -> None:
    calls: list[dict[str, Any]] = []

    class FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            self.messages = messages_cls(calls)

    monkeypatch.setattr(anthropic_provider, "AsyncAnthropic", FakeClient)
    provider = anthropic_provider.AnthropicProvider("sk-ant-test", "claude-test")
    result = await provider.complete(
        [Message(role="user", content="नमस्ते")],
        temperature=0.7,
        max_tokens=256,
    )

    assert len(calls) == 1
    assert ("temperature" in calls[0]) is expect_temperature
    if expect_temperature:
        assert calls[0]["temperature"] == 0.7
    assert result.text == "Hello in Hindi: नमस्ते"
    assert result.input_tokens == 11
    assert result.output_tokens == 4
    assert result.total_tokens == 15
