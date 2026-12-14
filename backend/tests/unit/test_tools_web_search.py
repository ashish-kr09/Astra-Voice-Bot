from __future__ import annotations

import pytest

from astra.tools.base import ToolContext
from astra.tools.builtin.web_search import WebSearchTool


@pytest.mark.asyncio
async def test_web_search_no_provider(monkeypatch, tmp_path) -> None:
    # Force ddgs missing and no searxng.
    import astra.tools.builtin.web_search as ws

    monkeypatch.setattr(ws, "_DDGS", None)
    tool = WebSearchTool(searxng_url="")
    ctx = ToolContext(
        session_id="s1", user_name="U", assistant_name="Astra", data_dir=str(tmp_path)
    )
    res = await tool.run({"query": "test"}, ctx)
    assert not res.ok
    assert "unavailable" in (res.error or "").lower()


@pytest.mark.asyncio
async def test_web_search_empty_query(tmp_path) -> None:
    tool = WebSearchTool()
    ctx = ToolContext(
        session_id="s1", user_name="U", assistant_name="Astra", data_dir=str(tmp_path)
    )
    res = await tool.run({"query": ""}, ctx)
    assert not res.ok
