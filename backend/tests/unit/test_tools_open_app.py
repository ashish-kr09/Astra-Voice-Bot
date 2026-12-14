from __future__ import annotations

import sys

import pytest

from astra.tools.base import ToolContext
from astra.tools.builtin.open_app import OpenAppTool


@pytest.mark.asyncio
async def test_open_app_rejects_shell_chars(tmp_path) -> None:
    tool = OpenAppTool()
    ctx = ToolContext(
        session_id="s1", user_name="U", assistant_name="Astra", data_dir=str(tmp_path)
    )
    res = await tool.run({"target": "notepad & whoami"}, ctx)
    assert not res.ok
    assert "disallowed" in (res.error or "").lower()


@pytest.mark.asyncio
async def test_open_app_dispatch(monkeypatch, tmp_path) -> None:
    tool = OpenAppTool()
    ctx = ToolContext(
        session_id="s1", user_name="U", assistant_name="Astra", data_dir=str(tmp_path)
    )

    called = {}

    if sys.platform.startswith("win"):

        def fake_startfile(target):
            called["target"] = target

        monkeypatch.setattr("os.startfile", fake_startfile, raising=False)
    else:

        class P:
            pass

        def fake_popen(cmd, stdout=None, stderr=None):
            called["cmd"] = cmd
            return P()

        monkeypatch.setattr("subprocess.Popen", fake_popen)

    res = await tool.run({"target": "https://example.com"}, ctx)
    assert res.ok
    assert called
