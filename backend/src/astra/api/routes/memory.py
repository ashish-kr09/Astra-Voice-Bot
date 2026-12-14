from __future__ import annotations

from fastapi import APIRouter

from astra.services.runtime import Runtime

router = APIRouter()


@router.get("/memory/sessions")
async def memory_sessions() -> dict[str, object]:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    return {"sessions": runtime.memory.sessions()}


@router.get("/memory/{session_id}")
async def memory_session(session_id: str) -> dict[str, object]:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    messages = runtime.memory.get(session_id)
    return {
        "session_id": session_id,
        "messages": [
            {
                "role": m.role,
                "content": m.content,
                "name": m.name,
                "tool_call_id": m.tool_call_id,
                "tool_calls": [
                    {"id": tc.id, "name": tc.name, "arguments": tc.arguments} for tc in m.tool_calls
                ],
            }
            for m in messages
        ],
    }


@router.delete("/memory/{session_id}")
async def clear_memory(session_id: str) -> dict[str, object]:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    runtime.memory.clear(session_id)
    return {"cleared": session_id}
