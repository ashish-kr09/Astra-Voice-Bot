from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from astra.bus.events import ToolExecutionResult


@dataclass
class PermissionDecision:
    allowed: bool
    reason: str | None = None
    requires_confirmation: bool = False
    confirmation_id: str | None = None


class AuditLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        *,
        name: str,
        args: dict[str, Any],
        result: ToolExecutionResult,
        session_id: str,
    ) -> None:
        entry = {
            "ts": datetime.now(UTC).isoformat(),
            "session_id": session_id,
            "tool": name,
            "args": _safe_json(args),
            "ok": result.ok,
            "output": _safe_json(result.output),
            "error": result.error,
            "requires_confirmation": result.requires_confirmation,
            "confirmation_id": result.confirmation_id,
            "latency_ms": result.latency_ms,
        }
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def read_recent(self, limit: int = 100) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        items: list[dict[str, Any]] = []
        for line in lines[-limit:]:
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return items


def _safe_json(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except Exception:
        return str(value)
