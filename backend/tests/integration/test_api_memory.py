from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from astra.api.app import create_app
from astra.config import Settings
from astra.llm.types import LLMResponse
from astra.services.runtime import Runtime


class FakeProvider:
    name = "fake"

    async def complete(self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024):
        return LLMResponse(
            text="Hello! I am ready.",
            tool_calls=[],
            model="fake-model",
            input_tokens=12,
            output_tokens=5,
            total_tokens=17,
        )


def test_memory_endpoints_and_token_usage(tmp_path: Path) -> None:
    settings = Settings(ASTRA_DATA_DIR=tmp_path / ".astra")
    rt = Runtime(settings)
    rt.provider = FakeProvider()  # type: ignore[assignment]
    rt.orchestrator.provider = rt.provider  # type: ignore[assignment]
    client = TestClient(create_app(rt))

    chat = client.post("/api/chat", json={"text": "Hello"})
    assert chat.status_code == 200
    assert chat.json()["total_tokens"] == 17

    settings_resp = client.get("/api/settings")
    assert settings_resp.status_code == 200
    assert settings_resp.json()["llm_max_tokens"] == 1024
    assert settings_resp.json()["context_token_budget"] == 1200
    assert settings_resp.json()["persona_tone"] == "calm"

    profile = client.put(
        "/api/memory/profile",
        json={"key": "name", "value": "Ashish", "confidence": 0.9, "source": "user"},
    )
    assert profile.status_code == 200
    assert profile.json()["fact"]["value"] == "Ashish"
    assert client.get("/api/memory/profile").json()["facts"][0]["key"] == "name"

    ingest = client.post(
        "/api/memory/documents/text",
        json={"source": "manual.md", "text": "Astra uses local embeddings for memory recall."},
    )
    assert ingest.status_code == 200
    assert ingest.json()["chunks"] >= 1
    assert client.get("/api/memory/documents").json()["documents"][0]["source"] == "manual.md"

    search = client.get("/api/memory/search", params={"q": "local embeddings"})
    assert search.status_code == 200
    assert any(result["kind"] == "document" for result in search.json()["results"])

    consolidate = client.post("/api/memory/consolidate")
    assert consolidate.status_code == 200
    assert "stored" in consolidate.json()["counts"]

    assert client.delete("/api/memory/profile/name").status_code == 200
    assert client.delete("/api/memory/documents/manual.md").status_code == 200
