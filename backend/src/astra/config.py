from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Identity
    assistant_name: str = Field(default="Astra", alias="ASTRA_ASSISTANT_NAME")
    user_name: str = Field(default="User", alias="ASTRA_USER_NAME")
    env: Literal["development", "test", "production"] = Field(
        default="development", alias="ASTRA_ENV"
    )

    # Paths / storage
    data_dir: Path = Field(default=Path(".astra"), alias="ASTRA_DATA_DIR")
    log_level: str = Field(default="INFO", alias="ASTRA_LOG_LEVEL")

    # API
    api_host: str = Field(default="127.0.0.1", alias="ASTRA_API_HOST")
    api_port: int = Field(default=8000, alias="ASTRA_API_PORT")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="ASTRA_CORS_ORIGINS",
    )

    # LLM
    llm_provider: Literal["anthropic", "ollama"] = Field(
        default="anthropic", alias="ASTRA_LLM_PROVIDER"
    )
    anthropic_api_key: str = Field(default="", alias="ASTRA_ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-sonnet-4-20250514", alias="ASTRA_ANTHROPIC_MODEL")
    anthropic_fast_model: str = Field(
        default="claude-3-5-haiku-latest", alias="ASTRA_ANTHROPIC_FAST_MODEL"
    )
    ollama_base_url: str = Field(default="http://localhost:11434", alias="ASTRA_OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.2", alias="ASTRA_OLLAMA_MODEL")
    llm_timeout_seconds: float = Field(default=60.0, alias="ASTRA_LLM_TIMEOUT_SECONDS")

    # Bus
    bus_backend: Literal["memory", "redis"] = Field(default="memory", alias="ASTRA_BUS_BACKEND")
    redis_url: str = Field(default="redis://localhost:6379/0", alias="ASTRA_REDIS_URL")

    # Safety / privacy
    privacy_mode: bool = Field(default=False, alias="ASTRA_PRIVACY_MODE")
    require_confirmation_for_destructive: bool = Field(
        default=True,
        alias="ASTRA_REQUIRE_CONFIRMATION_FOR_DESTRUCTIVE",
    )
    shell_allowlist: str = Field(
        default="python,git,ls,dir,echo,type,cat", alias="ASTRA_SHELL_ALLOWLIST"
    )

    # Integrations
    searxng_url: str = Field(default="", alias="ASTRA_SEARXNG_URL")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def shell_allowlist_items(self) -> list[str]:
        return [s.strip().lower() for s in self.shell_allowlist.split(",") if s.strip()]

    def ensure_data_dir(self) -> Path:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "logs").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "memory").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "notes").mkdir(parents=True, exist_ok=True)
        return self.data_dir


def get_settings() -> Settings:
    return Settings()
