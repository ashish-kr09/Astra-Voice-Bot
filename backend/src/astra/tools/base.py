from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol


class PermissionTier(StrEnum):
    READ_ONLY = "read_only"  # auto
    REVERSIBLE = "reversible"  # auto, logged
    DESTRUCTIVE = "destructive"  # requires confirmation
    EXTERNAL = "external"  # requires confirmation (email/send/purchase)


@dataclass
class ToolContext:
    session_id: str
    user_name: str
    assistant_name: str
    data_dir: str
    confirmed: bool = False
    confirmation_id: str | None = None


@dataclass
class ToolResult:
    ok: bool
    output: Any = None
    error: str | None = None
    requires_confirmation: bool = False
    confirmation_id: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)


class Tool(Protocol):
    name: str
    description: str
    parameters: dict[str, Any]
    permission_tier: PermissionTier

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult: ...
