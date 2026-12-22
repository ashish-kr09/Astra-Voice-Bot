from __future__ import annotations

import pytest

from astra.bus.memory_bus import MemoryBus
from astra.config import Settings
from astra.core.audit import AuditLog
from astra.core.orchestrator import Orchestrator
from astra.core.permissions import PermissionManager
from astra.llm.types import LLMResponse, ToolCall
from astra.memory.embeddings import LocalHashEmbedder
from astra.memory.profile_store import ProfileStore
from astra.memory.rag import RagService
from astra.memory.short_term import ShortTermMemory
from astra.memory.vector_store import VectorMemoryStore
from astra.tools.base import PermissionTier, ToolContext, ToolResult
from astra.tools.executor import ToolExecutor
from astra.tools.registry import ToolRegistry


class FakeProvider:
    name = "fake"

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    async def complete(self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024):
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        )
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


@pytest.mark.asyncio
async def test_orchestrator_aggregates_tokens_and_forwards_llm_controls(tmp_path) -> None:
    settings = Settings(
        ASTRA_DATA_DIR=tmp_path / ".astra",
        ASTRA_LLM_TEMPERATURE=0.7,
        ASTRA_LLM_MAX_TOKENS=512,
    )
    registry = ToolRegistry()
    registry.register(EchoTool())
    executor = ToolExecutor(registry, PermissionManager(), AuditLog(tmp_path / "audit.log"))
    provider = FakeProvider(
        [
            LLMResponse(
                text=None,
                tool_calls=[ToolCall(id="c1", name="echo", arguments={"text": "hi"})],
                model="fake",
                input_tokens=20,
                output_tokens=8,
                total_tokens=28,
            ),
            LLMResponse(
                text="You said hi.",
                tool_calls=[],
                model="fake",
                input_tokens=30,
                output_tokens=6,
                total_tokens=36,
            ),
        ]
    )
    orch = Orchestrator(settings, provider, executor, ShortTermMemory())

    result = await orch.handle("say hi", session_id="s1")
    assert result.input_tokens == 50
    assert result.output_tokens == 14
    assert result.total_tokens == 64
    assert all(call["temperature"] == 0.7 and call["max_tokens"] == 512 for call in provider.calls)


@pytest.mark.asyncio
async def test_persona_customization_and_context_budget(tmp_path) -> None:
    settings = Settings(
        ASTRA_DATA_DIR=tmp_path / ".astra",
        ASTRA_PERSONA_TONE="technical",
        ASTRA_PERSONA_INSTRUCTIONS="Always give exact commands.",
        ASTRA_CONTEXT_TOKEN_BUDGET=160,
    )
    store = VectorMemoryStore(tmp_path / "memory.db", LocalHashEmbedder(dimension=128))
    profile = ProfileStore(tmp_path / "memory.db")
    await profile.set("project", "x" * 120, source="user")
    rag = RagService(store, chunk_size=800, chunk_overlap=0)
    await rag.ingest_text("Astra document. " * 60, "big.md")

    provider = FakeProvider([LLMResponse(text="Done.", tool_calls=[], model="fake")])
    orch = Orchestrator(
        settings,
        provider,
        ToolExecutor(ToolRegistry(), PermissionManager(), AuditLog(tmp_path / "audit.log")),
        ShortTermMemory(),
        long_term=store,
        profile=profile,
        rag=rag,
    )

    result = await orch.handle("what is the project?", session_id="s1")
    assert result.text == "Done."
    system = next(m.content for m in provider.calls[0]["messages"] if m.role == "system")
    assert "Technical and detail-oriented" in system
    assert "Always give exact commands." in system
    assert "Retrieved context" in system
    assert "User profile:" in system
    assert "Relevant documents:" not in system
    # Context stays inside the configured token budget.
    context = system.split("Retrieved context", 1)[1]
    assert Orchestrator._estimate_tokens(context) <= settings.context_token_budget


@pytest.mark.asyncio
async def test_orchestrator_multilingual_response(tmp_path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra")
    provider = FakeProvider([LLMResponse(text="Namaste!", tool_calls=[], model="fake")])
    orch = Orchestrator(
        settings,
        provider,
        ToolExecutor(ToolRegistry(), PermissionManager(), AuditLog(tmp_path / "audit.log")),
        ShortTermMemory(),
    )

    result = await orch.handle("bhai kaise ho, sab theek?", session_id="s1")
    assert result.language == "hi-Latn"
    assert result.language_name == "Hinglish (Romanized Hindi)"
    system = next(m.content for m in provider.calls[0]["messages"] if m.role == "system")
    assert "Language: The user's message is in Hinglish" in system
    assert "Reply in natural Hinglish" in system
