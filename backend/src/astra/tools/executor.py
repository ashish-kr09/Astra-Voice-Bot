from __future__ import annotations

import logging
import time
from typing import Any

from astra.bus.events import TOOL_CALL, TOOL_RESULT, ToolExecutionResult
from astra.core.audit import AuditLog
from astra.core.permissions import PermissionManager
from astra.tools.base import ToolContext, ToolResult
from astra.tools.registry import ToolRegistry

log = logging.getLogger(__name__)


class ToolExecutor:
    def __init__(
        self,
        registry: ToolRegistry,
        permissions: PermissionManager,
        audit: AuditLog,
    ) -> None:
        self.registry = registry
        self.permissions = permissions
        self.audit = audit

    async def execute(
        self,
        name: str,
        args: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolExecutionResult:
        start = time.perf_counter()
        tool = self.registry.get(name)
        if tool is None:
            result = ToolExecutionResult(name=name, ok=False, error=f"Unknown tool: {name}")
            self.audit.record(name=name, args=args, result=result, session_id=ctx.session_id)
            return result

        decision = self.permissions.check(tool.permission_tier, confirmed=ctx.confirmed)
        if not decision.allowed:
            latency_ms = (time.perf_counter() - start) * 1000
            result = ToolExecutionResult(
                name=name,
                ok=False,
                error=decision.reason,
                requires_confirmation=decision.requires_confirmation,
                confirmation_id=decision.confirmation_id,
                latency_ms=latency_ms,
            )
            self.audit.record(name=name, args=args, result=result, session_id=ctx.session_id)
            log.info(
                "tool_blocked",
                extra={
                    "event": TOOL_CALL,
                    "tool": name,
                    "tier": tool.permission_tier.value,
                    "outcome": "blocked",
                },
            )
            return result

        try:
            tool_result: ToolResult = await tool.run(args, ctx)
            latency_ms = (time.perf_counter() - start) * 1000
            result = ToolExecutionResult(
                name=name,
                ok=tool_result.ok,
                output=tool_result.output,
                error=tool_result.error,
                requires_confirmation=tool_result.requires_confirmation,
                confirmation_id=tool_result.confirmation_id,
                latency_ms=latency_ms,
            )
        except Exception as e:  # noqa: BLE001 - tool boundary
            latency_ms = (time.perf_counter() - start) * 1000
            log.exception("tool_error", extra={"event": TOOL_CALL, "tool": name})
            result = ToolExecutionResult(name=name, ok=False, error=str(e), latency_ms=latency_ms)

        self.audit.record(name=name, args=args, result=result, session_id=ctx.session_id)
        log.info(
            "tool_executed",
            extra={
                "event": TOOL_RESULT,
                "tool": name,
                "tier": tool.permission_tier.value,
                "latency_ms": round(result.latency_ms, 2),
                "outcome": "ok" if result.ok else "error",
            },
        )
        return result
