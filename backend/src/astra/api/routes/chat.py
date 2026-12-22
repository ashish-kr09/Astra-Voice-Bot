from __future__ import annotations

from typing import Any

from anthropic import AuthenticationError, PermissionDeniedError
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from astra.bus.events import ChatResponse
from astra.llm.types import LLMAuthError, LLMConfigError
from astra.services.runtime import Runtime

router = APIRouter()


class ChatIn(BaseModel):
    text: str
    session_id: str | None = None
    user_name: str | None = None
    confirmed: bool = False


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatIn) -> ChatResponse:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    session_id = body.session_id or runtime.new_session_id()
    try:
        result = await runtime.orchestrator.handle(
            body.text,
            session_id=session_id,
            user_name=body.user_name,
            confirmed=body.confirmed,
        )
    except Exception as e:  # noqa: BLE001
        status, detail = _friendly_error(e)
        raise HTTPException(status_code=status, detail=detail) from e

    return ChatResponse(
        session_id=result.session_id,
        text=result.text,
        tool_calls=[_to_tool_exec(tc) for tc in result.tool_calls],
        model=result.model,
        latency_ms=result.latency_ms,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
        language=result.language,
        language_name=result.language_name,
    )


@router.websocket("/ws/chat")
async def chat_ws(ws: WebSocket) -> None:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    await ws.accept()
    session_id = runtime.new_session_id()
    try:
        while True:
            data = await ws.receive_json()
            text = str(data.get("text", "")).strip()
            if not text:
                await ws.send_json({"type": "error", "error": "text is required"})
                continue
            session_id = str(data.get("session_id") or session_id)
            confirmed = bool(data.get("confirmed", False))
            await ws.send_json({"type": "status", "state": "thinking", "session_id": session_id})
            try:
                result = await runtime.orchestrator.handle(
                    text,
                    session_id=session_id,
                    confirmed=confirmed,
                )
                await ws.send_json(
                    {
                        "type": "response",
                        "session_id": result.session_id,
                        "text": result.text,
                        "tool_calls": result.tool_calls,
                        "model": result.model,
                        "latency_ms": result.latency_ms,
                        "input_tokens": result.input_tokens,
                        "output_tokens": result.output_tokens,
                        "total_tokens": result.total_tokens,
                        "language": result.language,
                        "language_name": result.language_name,
                    }
                )
            except Exception as e:  # noqa: BLE001
                _, detail = _friendly_error(e)
                await ws.send_json({"type": "error", "error": detail, "session_id": session_id})
    except WebSocketDisconnect:
        return


def _friendly_error(exc: Exception) -> tuple[int, str]:
    if isinstance(exc, LLMConfigError):
        return (503, str(exc))
    if isinstance(exc, (AuthenticationError, LLMAuthError)):
        return (
            401,
            "The LLM provider rejected the API key. Check that ASTRA_ANTHROPIC_API_KEY "
            "(or ANTHROPIC_API_KEY) is a valid sk-ant-... key with no surrounding quotes "
            "and redeploy after changing Vercel environment variables. You can also switch "
            "to another model with ASTRA_LLM_PROVIDER=openai-compatible (plus "
            "ASTRA_OPENAI_BASE_URL / ASTRA_OPENAI_API_KEY / ASTRA_OPENAI_MODEL) or "
            "ASTRA_LLM_PROVIDER=ollama. Provider detail: " + str(exc),
        )
    if isinstance(exc, PermissionDeniedError):
        return (403, f"Anthropic denied access for this API key: {exc}")
    return (500, str(exc))


def _to_tool_exec(tc: dict[str, Any]) -> Any:
    # ChatResponse expects ToolExecutionResult models; pydantic will coerce dicts.
    return tc
