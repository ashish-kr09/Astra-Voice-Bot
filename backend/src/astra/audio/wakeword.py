"""Wake word adapter (Phase 3). Planned: openWakeWord or Porcupine."""


class WakeWordDetector:
    async def detect(self, frame: bytes) -> bool:
        return False
