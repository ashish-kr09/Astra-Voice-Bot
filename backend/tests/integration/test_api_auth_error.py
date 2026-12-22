from __future__ import annotations

from pathlib import Path

import httpx
from anthropic import AuthenticationError
from fastapi.testclient import TestClient

from astra.api.app import create_app
from astra.config import Settings
from astra.services.runtime import Runtime


class RejectingProvider:
    name = "fake"

    async def complete(self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024):
        response = httpx.Response(
            401,
            request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
            json={
                "type": "error",
                "error": {"type": "authentication_error", "message": "Invalid bearer token"},
            },
        )
        raise AuthenticationError("Invalid bearer token", response=response, body=None)


def test_chat_reports_actionable_auth_error(tmp_path: Path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra")
    rt = Runtime(settings)
    rt.provider = RejectingProvider()  # type: ignore[assignment]
    rt.orchestrator.provider = rt.provider  # type: ignore[assignment]
    client = TestClient(create_app(rt))

    res = client.post("/api/chat", json={"text": "Hello"})
    assert res.status_code == 401
    assert "ASTRA_ANTHROPIC_API_KEY" in res.json()["detail"]
    assert "Invalid bearer token" in res.json()["detail"]


def test_anthropic_base_url_setting(tmp_path: Path) -> None:
    settings = Settings(
        ASTRA_DATA_DIR=tmp_path / ".astra",
        ASTRA_ANTHROPIC_BASE_URL="https://gateway.example.com/",
    )
    rt = Runtime(settings)
    assert rt.provider._client.base_url.host == "gateway.example.com"  # type: ignore[attr-defined]


def test_chat_reports_actionable_config_error(tmp_path: Path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra")
    rt = Runtime(settings)
    client = TestClient(create_app(rt))

    res = client.post("/api/chat", json={"text": "Hello"})
    assert res.status_code == 503
    assert "ASTRA_ANTHROPIC_API_KEY" in res.json()["detail"]
    assert "openai-compatible" in res.json()["detail"]
