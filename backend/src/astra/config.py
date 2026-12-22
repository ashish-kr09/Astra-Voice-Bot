from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from dotenv import dotenv_values
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from astra.core.language import SUPPORTED_LANGUAGES


class _StandardEnvKeySource(PydanticBaseSettingsSource):
    """Accept the conventional ANTHROPIC_API_KEY name as a low-priority fallback."""

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False

    def __call__(self) -> dict[str, Any]:
        for env_file in (".env", "../.env"):
            path = Path(env_file)
            if path.is_file():
                value = dotenv_values(path).get("ANTHROPIC_API_KEY")
                if value:
                    return {"ASTRA_ANTHROPIC_API_KEY": value}
        value = os.environ.get("ANTHROPIC_API_KEY")
        return {"ASTRA_ANTHROPIC_API_KEY": value} if value else {}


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
    llm_provider: Literal["anthropic", "ollama", "openai-compatible"] = Field(
        default="anthropic", alias="ASTRA_LLM_PROVIDER"
    )
    # ASTRA_ANTHROPIC_API_KEY takes priority; ANTHROPIC_API_KEY is accepted as a fallback.
    anthropic_api_key: str = Field(default="", alias="ASTRA_ANTHROPIC_API_KEY")
    anthropic_base_url: str = Field(default="", alias="ASTRA_ANTHROPIC_BASE_URL")
    anthropic_model: str = Field(default="claude-sonnet-4-20250514", alias="ASTRA_ANTHROPIC_MODEL")
    anthropic_fast_model: str = Field(
        default="claude-3-5-haiku-latest", alias="ASTRA_ANTHROPIC_FAST_MODEL"
    )
    ollama_base_url: str = Field(default="http://localhost:11434", alias="ASTRA_OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.2", alias="ASTRA_OLLAMA_MODEL")
    openai_base_url: str = Field(default="", alias="ASTRA_OPENAI_BASE_URL")
    openai_api_key: str = Field(default="", alias="ASTRA_OPENAI_API_KEY")
    openai_model: str = Field(default="", alias="ASTRA_OPENAI_MODEL")
    fallback_provider: Literal["", "ollama", "openai-compatible"] = Field(
        default="", alias="ASTRA_FALLBACK_PROVIDER"
    )
    llm_timeout_seconds: float = Field(default=60.0, alias="ASTRA_LLM_TIMEOUT_SECONDS")
    llm_temperature: float = Field(default=0.2, ge=0.0, le=2.0, alias="ASTRA_LLM_TEMPERATURE")
    llm_max_tokens: int = Field(default=1024, ge=64, le=8192, alias="ASTRA_LLM_MAX_TOKENS")
    context_token_budget: int = Field(
        default=1200, ge=100, le=8000, alias="ASTRA_CONTEXT_TOKEN_BUDGET"
    )

    # Persona / behavior customization
    persona_tone: Literal["calm", "concise", "warm", "formal", "technical", "witty"] = Field(
        default="calm", alias="ASTRA_PERSONA_TONE"
    )
    persona_instructions: str = Field(
        default="", max_length=2000, alias="ASTRA_PERSONA_INSTRUCTIONS"
    )
    reply_language: str = Field(default="auto", alias="ASTRA_REPLY_LANGUAGE")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
            _StandardEnvKeySource(settings_cls),
        )

    @field_validator("anthropic_api_key", "openai_api_key", "anthropic_base_url", "openai_base_url")
    @classmethod
    def _clean_credentials(cls, value: str) -> str:
        # Env var editors and copied values often add surrounding quotes or whitespace.
        cleaned = value.strip()
        if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
            cleaned = cleaned[1:-1].strip()
        return cleaned

    @field_validator("reply_language")
    @classmethod
    def _validate_reply_language(cls, value: str) -> str:
        if value != "auto" and value not in SUPPORTED_LANGUAGES:
            raise ValueError("ASTRA_REPLY_LANGUAGE must be 'auto' or a supported language code")
        return value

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

    # Memory / RAG (Phase 2)
    memory_enabled: bool = Field(default=True, alias="ASTRA_MEMORY_ENABLED")
    memory_db_path: str = Field(default="", alias="ASTRA_MEMORY_DB_PATH")
    memory_top_k: int = Field(default=5, ge=1, le=50, alias="ASTRA_MEMORY_TOP_K")
    consolidation_enabled: bool = Field(default=True, alias="ASTRA_CONSOLIDATION_ENABLED")
    rag_enabled: bool = Field(default=True, alias="ASTRA_RAG_ENABLED")
    rag_top_k: int = Field(default=5, ge=1, le=50, alias="ASTRA_RAG_TOP_K")
    rag_chunk_size: int = Field(default=800, ge=100, le=8000, alias="ASTRA_RAG_CHUNK_SIZE")
    rag_chunk_overlap: int = Field(default=120, ge=0, le=2000, alias="ASTRA_RAG_CHUNK_OVERLAP")
    documents_dir: str = Field(default="", alias="ASTRA_DOCUMENTS_DIR")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def shell_allowlist_items(self) -> list[str]:
        return [s.strip().lower() for s in self.shell_allowlist.split(",") if s.strip()]

    @property
    def memory_db_file(self) -> Path:
        if self.memory_db_path:
            return Path(self.memory_db_path)
        return self.data_dir / "memory" / "astra.sqlite3"

    @property
    def documents_path(self) -> Path:
        if self.documents_dir:
            return Path(self.documents_dir)
        return self.data_dir / "documents"

    def ensure_data_dir(self) -> Path:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "logs").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "memory").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "notes").mkdir(parents=True, exist_ok=True)
        self.documents_path.mkdir(parents=True, exist_ok=True)
        self.memory_db_file.parent.mkdir(parents=True, exist_ok=True)
        return self.data_dir


def get_settings() -> Settings:
    return Settings()
