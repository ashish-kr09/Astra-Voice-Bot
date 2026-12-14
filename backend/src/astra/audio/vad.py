"""VAD adapter (Phase 3). Planned: Silero VAD."""


class VoiceActivityDetector:
    def is_speech(self, frame: bytes) -> bool:
        return False
