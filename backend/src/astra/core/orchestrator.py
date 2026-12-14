from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from astra.bus.events import BRAIN_REQUEST, BRAIN_RESPONSE, Event
from astra.bus.memory_bus import MemoryBus
from astra.config import Settings
from astra.core.persona import build_system_prompt
from astra.core.router import ModelRouter
from astra.llm.base import LLMProvider
from astra.llm.types import Message, ToolSpec
from astra.memory.short_term import ShortTermMemory
from astra.tools.base import ToolContext
from astra.tools.executor import ToolExecutor

log = logging.getLogger(__name__)


@dataclass
class OrchestratorResult:
    session_id: str
    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    model: str | None = None
    latency_ms: float = 0.0


class Orchestrator:
    """Agent loop: LLM + tool calling + short-term memory."""

    def __init__(
        self,
        settings: Settings,
        provider: LLMProvider,
        tools: ToolExecutor,
        memory: ShortTermMemory,
        bus: MemoryBus | None = None,
        max_iterations: int = 6,
    ) -> None:
        self.settings = settings
        self.provider = provider
        self.tools = tools
        self.memory = memory
        self.bus = bus
        self.router = ModelRouter(settings)
        self.max_iterations = max_iterations

    async def handle(
        self,
        text: str,
        *,
        session_id: str,
        user_name: str | None = None,
        confirmed: bool = False,
    ) -> OrchestratorResult:
        start = time.perf_counter()
        user = user_name or self.settings.user_name
        await self._publish(BRAIN_REQUEST, session_id, {"text": text})

        self.memory.add(session_id, Message(role="user", content=text))

        system = build_system_prompt(self.settings)
        tool_specs = [
            ToolSpec(name=t.name, description=t.description, parameters=t.parameters)
            for t in self.tools.registry.all()
        ]
        decision = self.router.choose(text, has_tools=bool(tool_specs))
        model = decision.model

        all_tool_results: list[dict[str, Any]] = []
        final_text = ""

        for _ in range(self.max_iterations):
            messages = [Message(role="system", content=system), *self.memory.get(session_id)]
            response = await self.provider.complete(
                messages=messages,
                tools=tool_specs,
                model=model,
                temperature=0.2,
                max_tokens=1024,
            )
            if response.model:
                model = response.model

            if not response.tool_calls:
                final_text = response.text or "I don't have a response for that."
                self.memory.add(session_id, Message(role="assistant", content=final_text))
                break

            # Record assistant message with tool calls.
            self.memory.add(
                session_id,
                Message(role="assistant", content=response.text, tool_calls=response.tool_calls),
            )

            # Execute tool calls.
            for tc in response.tool_calls:
                ctx = ToolContext(
                    session_id=session_id,
                    user_name=user,
                    assistant_name=self.settings.assistant_name,
                    data_dir=str(self.settings.data_dir),
                    confirmed=confirmed,
                )
                result = await self.tools.execute(tc.name, tc.arguments, ctx)
                all_tool_results.append(result.model_dump())

                tool_content = json.dumps(
                    {
                        "ok": result.ok,
                        "output": result.output,
                        "error": result.error,
                        "requires_confirmation": result.requires_confirmation,
                        "confirmation_id": result.confirmation_id,
                    },
                    ensure_ascii=False,
                )
                self.memory.add(
                    session_id,
                    Message(role="tool", content=tool_content, tool_call_id=tc.id, name=tc.name),
                )

                # If confirmation is required, stop the loop and ask the user.
                if result.requires_confirmation:
                    final_text = (
                        f"{response.text + ' ' if response.text else ''}"
                        f"I can do that, but it needs your confirmation: {result.error} "
                        f"If you want me to proceed, reply with: `confirm {result.confirmation_id}`."
                    ).strip()
                    self.memory.add(session_id, Message(role="assistant", content=final_text))
                    latency_ms = (time.perf_counter() - start) * 1000
                    await self._publish(
                        BRAIN_RESPONSE, session_id, {"text": final_text, "model": model}
                    )
                    return OrchestratorResult(
                        session_id=session_id,
                        text=final_text,
                        tool_calls=all_tool_results,
                        model=model,
                        latency_ms=latency_ms,
                    )
        else:
            final_text = "I hit the maximum number of tool steps for this request. Please try a narrower ask."
            self.memory.add(session_id, Message(role="assistant", content=final_text))

        latency_ms = (time.perf_counter() - start) * 1000
        await self._publish(
            BRAIN_RESPONSE,
            session_id,
            {"text": final_text, "model": model, "latency_ms": latency_ms},
        )
        log.info(
            "brain_response",
            extra={"session_id": session_id, "latency_ms": round(latency_ms, 2), "model": model},
        )
        return OrchestratorResult(
            session_id=session_id,
            text=final_text,
            tool_calls=all_tool_results,
            model=model,
            latency_ms=latency_ms,
        )

    async def _publish(self, event_type: str, session_id: str, payload: dict[str, Any]) -> None:
        if self.bus is None:
            return
        await self.bus.publish(
            Event(type=event_type, source="brain", session_id=session_id, payload=payload)
        )
