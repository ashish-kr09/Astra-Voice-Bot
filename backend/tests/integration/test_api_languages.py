from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from astra.api.app import create_app
from astra.config import Settings
from astra.llm.types import LLMResponse
from astra.services.runtime import Runtime


class FakeProvider:
    name = "fake"

    async def complete(self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024):
        return LLMResponse(text="Hola!", tool_calls=[], model="fake-model")


def test_language_endpoints_and_chat_metadata(tmp_path: Path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra")
    rt = Runtime(settings)
    rt.provider = FakeProvider()  # type: ignore[assignment]
    rt.orchestrator.provider = rt.provider  # type: ignore[assignment]
    client = TestClient(create_app(rt))

    languages = client.get("/api/languages")
    assert languages.status_code == 200
    assert languages.json()["auto_detect"] is True
    assert any(item["code"] == "hi-Latn" for item in languages.json()["supported"])

    detected = client.post("/api/languages/detect", json={"text": "hola, ¿cómo estás?"})
    assert detected.status_code == 200
    assert detected.json()["language"] == "es"

    chat = client.post("/api/chat", json={"text": "hola, ¿cómo estás?"})
    assert chat.status_code == 200
    assert chat.json()["language"] == "es"
    assert chat.json()["language_name"] == "Spanish"

    assert client.get("/api/settings").json()["reply_language"] == "auto"


def test_invalid_reply_language_rejected() -> None:
    with pytest.raises(ValueError, match="ASTRA_REPLY_LANGUAGE"):
        Settings(ASTRA_REPLY_LANGUAGE="klingon")
