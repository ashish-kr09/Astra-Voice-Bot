from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Any

from astra.tools.base import PermissionTier, ToolContext, ToolResult


class OpenAppTool:
    name = "open_app"
    description = "Open an application or URL on the user's computer."
    permission_tier = PermissionTier.REVERSIBLE
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "target": {
                "type": "string",
                "description": "App name, executable, path, or URL to open (e.g. 'notepad', 'calculator', 'https://google.com').",
            }
        },
        "required": ["target"],
        "additionalProperties": False,
    }

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        target = str(args.get("target", "")).strip()
        if not target:
            return ToolResult(ok=False, error="target is required")

        # Safety: do not allow shell metacharacters; we do not use shell=True.
        forbidden = ["&", "|", ";", ">", "<", "`", "$(", "\n", "\r"]
        if any(ch in target for ch in forbidden):
            return ToolResult(ok=False, error="Target contains disallowed shell characters.")

        try:
            if sys.platform.startswith("win"):
                # os.startfile handles apps, files, and URLs.
                os.startfile(target)  # type: ignore[attr-defined]
                return ToolResult(ok=True, output={"opened": target, "method": "os.startfile"})

            if sys.platform == "darwin":
                cmd = ["open", target]
            else:
                # Linux
                opener = "xdg-open"
                if not shutil.which(opener):
                    return ToolResult(ok=False, error="xdg-open not found on this system.")
                cmd = [opener, target]

            # Non-blocking spawn; process launch is quick and is not awaited.
            subprocess.Popen(  # noqa: S603, ASYNC220
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return ToolResult(ok=True, output={"opened": target, "method": "subprocess"})
        except Exception as e:  # noqa: BLE001
            return ToolResult(ok=False, error=f"Failed to open '{target}': {e}")
