from __future__ import annotations

import json
from pathlib import Path

import pytest

from astra.config import Settings
from astra.core.audit import AuditLog
from astra.core.orchestrator import Orchestrator
from astra.core.permissions import PermissionManager
from astra.llm.types import LLMResponse, ToolCall
from astra.memory.short_term import ShortTermMemory
from astra.tools.builtin.notes import NotesTool
from astra.tools.builtin.open_app import OpenAppTool
from astra.tools.builtin.reminders import RemindersTool
from astra.tools.builtin.time_tool import TimeTool
from astra.tools.builtin.web_search import WebSearchTool
from astra.tools.executor import ToolExecutor
from astra.tools.registry import ToolRegistry


def load_cases() -> list[dict]:
    path = Path(__file__).with_name("eval_commands.json")
    return json.loads(path.read_text(encoding="utf-8"))


class ScriptedProvider:
    """A tiny deterministic provider for evals.

    It selects tools by simple keyword rules so the eval verifies the tool wiring
    and orchestrator loop without requiring a live LLM key. Replace with a real
    provider for end-to-end model evals.
    """

    name = "scripted"

    async def complete(self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024):
        # If the last message is a tool result, finish.
        if messages and messages[-1].role == "tool":
            return LLMResponse(text="Done.", tool_calls=[], model="scripted")

        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "") or ""
        t = last_user.lower()
        calls: list[ToolCall] = []
        if any(k in t for k in ["time", "date", "day is it"]):
            calls.append(ToolCall(id="t1", name="get_time", arguments={}))
        if any(k in t for k in ["search", "look up", "find", "news", "weather"]):
            # extract a rough query
            q = last_user
            for prefix in ["search the web for", "search for", "look up", "find", "use web search"]:
                q = q.lower().replace(prefix, "")
            calls.append(
                ToolCall(
                    id="t2", name="web_search", arguments={"query": q.strip(" ?") or last_user}
                )
            )
        if any(k in t for k in ["open", "launch"]):
            target = last_user
            for prefix in ["open the browser to", "open", "launch"]:
                target = target.lower().replace(prefix, "")
            calls.append(ToolCall(id="t3", name="open_app", arguments={"target": target.strip()}))
        if "note" in t:
            if "list" in t or "show" in t:
                calls.append(ToolCall(id="t4", name="notes", arguments={"action": "list"}))
            elif "search" in t:
                calls.append(
                    ToolCall(id="t4", name="notes", arguments={"action": "search", "query": "milk"})
                )
            else:
                calls.append(
                    ToolCall(
                        id="t4",
                        name="notes",
                        arguments={"action": "create", "title": "Note", "content": last_user},
                    )
                )
        if any(k in t for k in ["remind", "reminder", "timer"]):
            if "list" in t or "show" in t or "pending" in t:
                calls.append(ToolCall(id="t5", name="reminders", arguments={"action": "list"}))
            else:
                calls.append(
                    ToolCall(
                        id="t5",
                        name="reminders",
                        arguments={"action": "create", "message": "reminder", "due_in_minutes": 5},
                    )
                )

        if calls:
            return LLMResponse(text=None, tool_calls=calls, model="scripted")
        return LLMResponse(text="Hi!", tool_calls=[], model="scripted")


@pytest.mark.asyncio
@pytest.mark.parametrize("case", load_cases(), ids=[c["id"] for c in load_cases()])
async def test_eval_command(case: dict, tmp_path: Path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra", ASTRA_LLM_PROVIDER="anthropic")
    settings.ensure_data_dir()

    registry = ToolRegistry()
    registry.register_many(
        [TimeTool(), WebSearchTool(), OpenAppTool(), NotesTool(), RemindersTool()]
    )
    executor = ToolExecutor(registry, PermissionManager(), AuditLog(tmp_path / "audit.log"))
    memory = ShortTermMemory()
    provider = ScriptedProvider()
    orch = Orchestrator(settings, provider, executor, memory, bus=None)  # type: ignore[arg-type]

    result = await orch.handle(case["text"], session_id=f"eval-{case['id']}")
    called = [tc["name"] for tc in result.tool_calls]
    for expected in case["expected_tools"]:
        assert expected in called, f"expected {expected} in {called} for {case['id']}"
    if not case["expected_tools"]:
        assert called == []
    if "expected_language" in case:
        assert result.language == case["expected_language"], (
            f"expected language {case['expected_language']} got {result.language} for {case['id']}"
        )
