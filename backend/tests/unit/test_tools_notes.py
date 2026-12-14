from __future__ import annotations

import pytest

from astra.tools.base import ToolContext
from astra.tools.builtin.notes import NotesTool


@pytest.mark.asyncio
async def test_notes_create_list_read_delete(tmp_path) -> None:
    tool = NotesTool()
    ctx = ToolContext(
        session_id="s1", user_name="U", assistant_name="Astra", data_dir=str(tmp_path)
    )

    created = await tool.run({"action": "create", "title": "Test", "content": "Hello world"}, ctx)
    assert created.ok
    note_id = created.output["created"]["id"]

    listed = await tool.run({"action": "list"}, ctx)
    assert listed.ok
    assert listed.output["count"] == 1

    read = await tool.run({"action": "read", "note_id": note_id}, ctx)
    assert read.ok
    assert read.output["content"] == "Hello world"

    search = await tool.run({"action": "search", "query": "hello"}, ctx)
    assert search.ok
    assert len(search.output["results"]) == 1

    deleted = await tool.run({"action": "delete", "note_id": note_id}, ctx)
    assert deleted.ok
    assert deleted.output["existed"] is True
