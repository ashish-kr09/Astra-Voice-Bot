from __future__ import annotations

import pytest

from astra.bus.memory_bus import MemoryBus
from astra.config import Settings
from astra.core.audit import AuditLog
from astra.core.orchestrator import Orchestrator
from astra.core.permissions import PermissionManager
from astra.llm.types import LLMResponse, ToolCall
from astra.memory.short_term import ShortTermMemory
from astra.tools.base import PermissionTier, ToolContext, ToolResult
from astra.tools.executor import ToolExecutor
from astra.tools.registry import ToolRegistry


class FakeProvider:
    name = "fake"

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    async def complete(self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024):
        self.calls.append({"messages": messages, "tools": tools, "model": model})
        return self._responses.pop(0)


class EchoTool:
    name = "echo"
    description = "Echo text back"
    permission_tier = PermissionTier.READ_ONLY
    parameters = {
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"],
    }

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output={"echo": args["text"]})


@pytest.mark.asyncio
async def test_orchestrator_tool_call_loop(tmp_path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra", ASTRA_LLM_PROVIDER="anthropic")
    settings.ensure_data_dir()
    registry = ToolRegistry()
    registry.register(EchoTool())
    executor = ToolExecutor(registry, PermissionManager(), AuditLog(tmp_path / "audit.log"))
    memory = ShortTermMemory()
    bus = MemoryBus()

    provider = FakeProvider(
        [
            LLMResponse(
                text=None,
                tool_calls=[ToolCall(id="c1", name="echo", arguments={"text": "hi"})],
                model="fake",
            ),
            LLMResponse(text="You said hi.", tool_calls=[], model="fake"),
        ]
    )
    orch = Orchestrator(settings, provider, executor, memory, bus=bus)  # type: ignore[arg-type]

    result = await orch.handle("say hi", session_id="s1")
    assert result.text == "You said hi."
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0]["name"] == "echo"
    assert result.tool_calls[0]["ok"] is True

    # Ensure tool result was fed back to the model.
    second_call_messages = provider.calls[1]["messages"]
    assert any(m.role == "tool" and m.name == "echo" for m in second_call_messages)


class DestructiveTool:
    name = "danger"
    description = "Dangerous action"
    permission_tier = PermissionTier.DESTRUCTIVE
    parameters = {"type": "object", "properties": {}}

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output={"did": "thing"})


@pytest.mark.asyncio
async def test_orchestrator_requires_confirmation(tmp_path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra")
    registry = ToolRegistry()
    registry.register(DestructiveTool())
    executor = ToolExecutor(
        registry,
        PermissionManager(require_confirmation_for_destructive=True),
        AuditLog(tmp_path / "audit.log"),
    )
    memory = ShortTermMemory()
    provider = FakeProvider(
        [
            LLMResponse(
                text="Doing it.",
                tool_calls=[ToolCall(id="c1", name="danger", arguments={})],
                model="fake",
            )
        ]
    )
    orch = Orchestrator(settings, provider, executor, memory, bus=None)

    result = await orch.handle("do danger", session_id="s1")
    assert "confirmation" in result.text.lower()
    assert result.tool_calls[0]["requires_confirmation"] is True
