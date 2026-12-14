from __future__ import annotations

import pytest

from astra.tools.base import ToolContext
from astra.tools.builtin.time_tool import TimeTool


@pytest.mark.asyncio
async def test_time_tool(tmp_path) -> None:
    tool = TimeTool()
    ctx = ToolContext(
        session_id="s1", user_name="U", assistant_name="Astra", data_dir=str(tmp_path)
    )
    res = await tool.run({}, ctx)
    assert res.ok
    assert "local_iso" in res.output
    assert "human" in res.output
