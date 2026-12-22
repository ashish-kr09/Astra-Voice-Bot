from __future__ import annotations

import pytest

from astra.core.language import SUPPORTED_LANGUAGES, detect_language, language_guidance


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("what time is it?", "en"),
        ("I need a reminder in 10 minutes to drink water", "en"),
        ("नमस्ते, आप कौन हैं?", "hi"),
        ("bhai kaise ho, sab theek?", "hi-Latn"),
        ("mujhe time batao na bhai", "hi-Latn"),
        ("hola, ¿cómo estás?", "es"),
        ("bonjour, comment ça va ?", "fr"),
        ("guten tag, wie geht es dir?", "de"),
        ("olá, como vai você?", "pt"),
        ("ciao, come stai?", "it"),
        ("merhaba nasılsın", "tr"),
        ("Привет, как дела?", "ru"),
        ("你好，你是谁？", "zh"),
        ("こんにちは、元気ですか", "ja"),
        ("안녕하세요", "ko"),
        ("مرحبا كيف حالك", "ar"),
        ("", "en"),
    ],
)
def test_detect_language(text: str, expected: str) -> None:
    detection = detect_language(text)
    assert detection.language == expected
    assert detection.name == SUPPORTED_LANGUAGES[expected]
    assert 0.0 < detection.confidence <= 0.99


def test_language_guidance_auto_and_pinned() -> None:
    hinglish = language_guidance(detect_language("bhai kaise ho?"))
    assert "Hinglish" in hinglish
    assert "switch" in hinglish.lower()

    hindi = language_guidance(detect_language("नमस्ते"))
    assert "Hindi" in hindi

    pinned = language_guidance(detect_language("नमस्ते"), reply_language="es")
    assert "Always reply in Spanish" in pinned
