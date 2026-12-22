from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(UTC)


class Event(BaseModel):
    """Typed event envelope used across the internal bus."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    type: str
    ts: datetime = Field(default_factory=utcnow)
    source: str = "system"
    session_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


# Common event type constants (services may also use their own namespaced strings).
AUDIO_WAKE = "audio.wake"
AUDIO_FRAME = "audio.frame"
AUDIO_BARGE_IN = "audio.barge_in"
STT_PARTIAL = "stt.partial"
STT_FINAL = "stt.final"
BRAIN_REQUEST = "brain.request"
BRAIN_RESPONSE = "brain.response"
BRAIN_STREAM = "brain.stream"
TOOL_CALL = "tool.call"
TOOL_RESULT = "tool.result"
TOOL_CONFIRM = "tool.confirm"
MEMORY_STORE = "memory.store"
MEMORY_RECALL = "memory.recall"
TTS_SPEAK = "tts.speak"
TTS_CHUNK = "tts.chunk"
VISION_CAPTURE = "vision.capture"
PROACTIVE_TRIGGER = "proactive.trigger"


class ChatRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    text: str
    user_name: str | None = None
    stream: bool = False


class ToolCallRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecutionResult(BaseModel):
    name: str
    ok: bool
    output: Any = None
    error: str | None = None
    requires_confirmation: bool = False
    confirmation_id: str | None = None
    latency_ms: float = 0.0


class ChatResponse(BaseModel):
    session_id: str
    text: str
    tool_calls: list[ToolExecutionResult] = Field(default_factory=list)
    model: str | None = None
    latency_ms: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    language: str = "en"
    language_name: str = "English"


Role = Literal["system", "user", "assistant", "tool"]
