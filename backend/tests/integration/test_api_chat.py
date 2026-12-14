from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from astra.api.app import create_app
from astra.config import Settings
from astra.llm.types import LLMResponse
from astra.services.runtime import Runtime


class FakeProvider:
    name = "fake"

    async def complete(self, messages, tools=None, *, model=None, temperature=0.2, max_tokens=1024):
        # Return a simple response that doesn't call tools.
        return LLMResponse(text="Hello! I am ready.", tool_calls=[], model="fake-model")


@pytest.fixture()
def client(tmp_path):
    settings = Settings(
        ASTRA_DATA_DIR=tmp_path / ".astra",
        ASTRA_LLM_PROVIDER="anthropic",
        ASTRA_ANTHROPIC_API_KEY="test",
        ASTRA_BUS_BACKEND="memory",
    )
    rt = Runtime(settings)
    rt.provider = FakeProvider()  # type: ignore[assignment]
    rt.orchestrator.provider = rt.provider  # type: ignore[assignment]
    app = create_app(rt)
    return TestClient(app)


def test_health(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_chat(client: TestClient) -> None:
    r = client.post("/api/chat", json={"text": "Hello"})
    assert r.status_code == 200
    data = r.json()
    assert data["text"] == "Hello! I am ready."
    assert data["session_id"]


def test_list_tools(client: TestClient) -> None:
    r = client.get("/api/tools")
    assert r.status_code == 200
    names = [t["name"] for t in r.json()["tools"]]
    assert "get_time" in names
    assert "web_search" in names
    assert "open_app" in names
    assert "notes" in names
    assert "reminders" in names
