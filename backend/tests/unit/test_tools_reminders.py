from __future__ import annotations

import pytest

from astra.tools.base import ToolContext
from astra.tools.builtin.reminders import RemindersTool


@pytest.mark.asyncio
async def test_reminders_create_list_complete_delete(tmp_path) -> None:
    tool = RemindersTool()
    ctx = ToolContext(
        session_id="s1", user_name="U", assistant_name="Astra", data_dir=str(tmp_path)
    )

    created = await tool.run({"action": "create", "message": "Stretch", "due_in_minutes": 10}, ctx)
    assert created.ok
    rid = created.output["created"]["id"]

    listed = await tool.run({"action": "list"}, ctx)
    assert listed.ok
    assert listed.output["count"] == 1

    done = await tool.run({"action": "complete", "reminder_id": rid}, ctx)
    assert done.ok

    deleted = await tool.run({"action": "delete", "reminder_id": rid}, ctx)
    assert deleted.ok
    assert deleted.output["existed"] is True
