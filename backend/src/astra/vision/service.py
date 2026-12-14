"""Vision service (Phase 5).

Responsibilities: screen capture and webcam understanding via a vision-capable model.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class VisionResult:
    description: str
    text: str | None = None


class VisionService:
    async def describe_screen(self, prompt: str) -> VisionResult:
        return VisionResult(description="Vision service not implemented yet (Phase 5).")
