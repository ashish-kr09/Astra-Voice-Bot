from __future__ import annotations

from pathlib import Path

from astra.config import Settings


def test_settings_defaults(tmp_path: Path) -> None:
    s = Settings(ASTRA_DATA_DIR=tmp_path / "data")
    assert s.assistant_name == "Astra"
    assert s.llm_provider in ("anthropic", "ollama")
    assert s.cors_origin_list


def test_ensure_data_dir(tmp_path: Path) -> None:
    s = Settings(ASTRA_DATA_DIR=tmp_path / "data")
    p = s.ensure_data_dir()
    assert (p / "logs").exists()
    assert (p / "memory").exists()
    assert (p / "notes").exists()
