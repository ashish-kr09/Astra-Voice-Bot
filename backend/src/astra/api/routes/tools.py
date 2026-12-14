from __future__ import annotations

from fastapi import APIRouter

from astra.services.runtime import Runtime

router = APIRouter()


@router.get("/tools")
async def list_tools() -> dict[str, object]:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    return {"tools": runtime.tool_registry.specs()}


@router.get("/audit")
async def audit_log(limit: int = 100) -> dict[str, object]:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    return {"items": runtime.audit.read_recent(limit=limit)}
