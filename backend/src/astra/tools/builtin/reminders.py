from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from astra.tools.base import PermissionTier, ToolContext, ToolResult


@dataclass
class Reminder:
    id: str
    message: str
    due_at: str
    created_at: str
    status: str = "pending"  # pending|done|cancelled


class RemindersTool:
    name = "reminders"
    description = "Create, list, complete, or delete reminders/timers stored locally."
    permission_tier = PermissionTier.REVERSIBLE
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["create", "list", "complete", "delete"]},
            "message": {"type": "string", "description": "Reminder message."},
            "due_in_minutes": {"type": "number", "description": "Due time from now in minutes."},
            "due_at": {
                "type": "string",
                "description": "ISO 8601 due time (alternative to due_in_minutes).",
            },
            "reminder_id": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
        },
        "required": ["action"],
        "additionalProperties": False,
    }

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        action = str(args.get("action", "")).lower()
        store_path = Path(ctx.data_dir) / "reminders.json"
        store_path.parent.mkdir(parents=True, exist_ok=True)
        items = self._load(store_path)

        if action == "create":
            message = str(args.get("message") or "").strip()
            if not message:
                return ToolResult(ok=False, error="message is required to create a reminder")
            due_at = self._resolve_due(args)
            if due_at is None:
                return ToolResult(ok=False, error="Provide due_in_minutes or a valid ISO due_at")
            now = datetime.now(UTC)
            reminder = Reminder(
                id=str(uuid4())[:8],
                message=message,
                due_at=due_at.isoformat(),
                created_at=now.isoformat(),
                status="pending",
            )
            items.append(asdict(reminder))
            self._save(store_path, items)
            return ToolResult(ok=True, output={"created": asdict(reminder)})

        if action == "list":
            limit = int(args.get("limit", 20))
            now = datetime.now(UTC)
            enriched = []
            for r in sorted(items, key=lambda x: x.get("due_at", "")):
                due = self._parse_dt(str(r.get("due_at")))
                enriched.append(
                    {**r, "is_overdue": bool(due and due <= now and r.get("status") == "pending")}
                )
            return ToolResult(ok=True, output={"reminders": enriched[:limit], "count": len(items)})

        if action == "complete":
            rid = str(args.get("reminder_id") or "").strip()
            if not rid:
                return ToolResult(ok=False, error="reminder_id is required")
            found = False
            for r in items:
                if r.get("id") == rid:
                    r["status"] = "done"
                    found = True
                    break
            self._save(store_path, items)
            return ToolResult(
                ok=found,
                output={"completed": rid} if found else None,
                error=None if found else "Reminder not found",
            )

        if action == "delete":
            rid = str(args.get("reminder_id") or "").strip()
            if not rid:
                return ToolResult(ok=False, error="reminder_id is required")
            new_items = [r for r in items if r.get("id") != rid]
            deleted = len(new_items) != len(items)
            self._save(store_path, new_items)
            return ToolResult(ok=True, output={"deleted": rid, "existed": deleted})

        return ToolResult(ok=False, error=f"Unsupported action: {action}")

    def _resolve_due(self, args: dict[str, Any]) -> datetime | None:
        if args.get("due_in_minutes") is not None:
            try:
                minutes = float(args["due_in_minutes"])
            except (TypeError, ValueError):
                return None
            if minutes < 0:
                return None
            return datetime.now(UTC) + timedelta(minutes=minutes)
        due_at = args.get("due_at")
        if isinstance(due_at, str) and due_at.strip():
            return self._parse_dt(due_at.strip())
        return None

    def _parse_dt(self, value: str) -> datetime | None:
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            return dt.astimezone(UTC)
        except Exception:
            return None

    def _load(self, path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save(self, path: Path, items: list[dict[str, Any]]) -> None:
        path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
