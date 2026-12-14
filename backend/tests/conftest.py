from __future__ import annotations

from pathlib import Path

import pytest

from astra.config import Settings


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        ASTRA_ASSISTANT_NAME="Astra",
        ASTRA_USER_NAME="TestUser",
        ASTRA_ENV="test",
        ASTRA_DATA_DIR=tmp_path / ".astra",
        ASTRA_LLM_PROVIDER="anthropic",
        ASTRA_ANTHROPIC_API_KEY="test-key",
        ASTRA_BUS_BACKEND="memory",
        ASTRA_PRIVACY_MODE=True,
    )
