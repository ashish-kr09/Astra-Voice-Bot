from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from astra.tools.base import PermissionTier, ToolContext, ToolResult


class TimeTool:
    name = "get_time"
    description = "Get the current local and UTC date/time."
    permission_tier = PermissionTier.READ_ONLY
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "timezone_hint": {
                "type": "string",
                "description": "Optional timezone hint for display (informational only in Phase 1).",
            }
        },
        "additionalProperties": False,
    }

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        now_local = datetime.now().astimezone()
        now_utc = datetime.now(UTC)
        return ToolResult(
            ok=True,
            output={
                "local_iso": now_local.isoformat(),
                "utc_iso": now_utc.isoformat(),
                "human": now_local.strftime("%A, %B %d, %Y %I:%M %p %Z"),
                "timezone_hint": args.get("timezone_hint"),
            },
        )
