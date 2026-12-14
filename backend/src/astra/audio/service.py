"""Audio I/O service (Phase 3).

Responsibilities: mic capture, wake-word detection (openWakeWord/Porcupine),
VAD (Silero), noise suppression, echo cancellation, barge-in handling.
This module defines the service boundary and interface for later implementation.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AudioEvent:
    kind: str  # wake|frame|barge_in|speech_start|speech_end
    payload: dict[str, object]


class AudioService:
    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None
