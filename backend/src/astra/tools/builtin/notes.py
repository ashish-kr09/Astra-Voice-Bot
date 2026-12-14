from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from astra.tools.base import PermissionTier, ToolContext, ToolResult


class NotesTool:
    name = "notes"
    description = "Create, list, read, search, or delete personal notes stored locally."
    permission_tier = PermissionTier.REVERSIBLE
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["create", "list", "read", "search", "delete"],
            },
            "title": {"type": "string"},
            "content": {"type": "string"},
            "note_id": {"type": "string"},
            "query": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
        },
        "required": ["action"],
        "additionalProperties": False,
    }

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        action = str(args.get("action", "")).lower()
        notes_dir = Path(ctx.data_dir) / "notes"
        notes_dir.mkdir(parents=True, exist_ok=True)
        index_path = notes_dir / "index.json"
        index = self._load_index(index_path)

        if action == "create":
            title = str(args.get("title") or "Untitled").strip() or "Untitled"
            content = str(args.get("content") or "").strip()
            if not content:
                return ToolResult(ok=False, error="content is required to create a note")
            note_id = str(uuid4())[:8]
            now = datetime.now(UTC).isoformat()
            note = {
                "id": note_id,
                "title": title,
                "content": content,
                "created_at": now,
                "updated_at": now,
            }
            (notes_dir / f"{note_id}.json").write_text(
                json.dumps(note, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            index[note_id] = {"id": note_id, "title": title, "created_at": now, "updated_at": now}
            self._save_index(index_path, index)
            return ToolResult(ok=True, output={"created": note})

        if action == "list":
            limit = int(args.get("limit", 10))
            items = sorted(index.values(), key=lambda x: x.get("updated_at", ""), reverse=True)[
                :limit
            ]
            return ToolResult(ok=True, output={"notes": items, "count": len(items)})

        if action == "read":
            note_id = str(args.get("note_id") or "").strip()
            if not note_id:
                return ToolResult(ok=False, error="note_id is required for read")
            path = notes_dir / f"{note_id}.json"
            if not path.exists():
                return ToolResult(ok=False, error=f"Note not found: {note_id}")
            return ToolResult(ok=True, output=json.loads(path.read_text(encoding="utf-8")))

        if action == "search":
            query = str(args.get("query") or "").strip().lower()
            if not query:
                return ToolResult(ok=False, error="query is required for search")
            matches = []
            for meta in index.values():
                path = notes_dir / f"{meta['id']}.json"
                if not path.exists():
                    continue
                note = json.loads(path.read_text(encoding="utf-8"))
                hay = f"{note.get('title', '')}\n{note.get('content', '')}".lower()
                if query in hay:
                    matches.append(
                        {"id": note["id"], "title": note["title"], "snippet": note["content"][:200]}
                    )
            return ToolResult(ok=True, output={"query": query, "results": matches})

        if action == "delete":
            note_id = str(args.get("note_id") or "").strip()
            if not note_id:
                return ToolResult(ok=False, error="note_id is required for delete")
            path = notes_dir / f"{note_id}.json"
            if path.exists():
                path.unlink()
            existed = note_id in index
            index.pop(note_id, None)
            self._save_index(index_path, index)
            return ToolResult(ok=True, output={"deleted": note_id, "existed": existed})

        return ToolResult(ok=False, error=f"Unsupported action: {action}")

    def _load_index(self, path: Path) -> dict[str, dict[str, Any]]:
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_index(self, path: Path, index: dict[str, dict[str, Any]]) -> None:
        path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
