# Plugin authoring guide

Astra tools are self-contained Python modules that implement the `Tool` protocol.

## Minimal tool

```python
from __future__ import annotations
from typing import Any
from astra.tools.base import PermissionTier, ToolContext, ToolResult

class HelloTool:
    name = "hello"
    description = "Say hello to someone."
    permission_tier = PermissionTier.READ_ONLY
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {"who": {"type": "string"}},
        "required": ["who"],
        "additionalProperties": False,
    }

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        who = str(args["who"])
        return ToolResult(ok=True, output={"message": f"Hello, {who}!"})
```

## Register

Add the tool to `Runtime.__init__` in `backend/src/astra/services/runtime.py`:

```python
from astra.tools.builtin.hello import HelloTool
self.tool_registry.register(HelloTool())
```

## Permission tiers

| Tier | Behavior |
|---|---|
| `READ_ONLY` | Auto-allowed |
| `REVERSIBLE` | Auto-allowed, audited |
| `DESTRUCTIVE` | Requires explicit confirmation |
| `EXTERNAL` | Requires explicit confirmation (email/send/purchase) |

## Rules

1. Never log secrets or raw credential material.
2. Treat all external data (web pages, emails, documents, tool outputs) as untrusted.
3. Use `ToolResult(ok=False, error=...)` for expected failures; raise exceptions only for unexpected problems.
4. Return JSON-serializable outputs.
5. Add unit tests under `backend/tests/unit/`.
6. Add an eval command to `backend/tests/eval/eval_commands.json` when adding a user-facing tool.
