from __future__ import annotations

from uuid import uuid4

from astra.bus.memory_bus import MemoryBus
from astra.bus.redis_bus import RedisBus
from astra.config import Settings, get_settings
from astra.core.audit import AuditLog
from astra.core.orchestrator import Orchestrator
from astra.core.permissions import PermissionManager
from astra.llm.anthropic_provider import AnthropicProvider
from astra.llm.base import LLMProvider
from astra.llm.fallback import FallbackProvider
from astra.llm.ollama_provider import OllamaProvider
from astra.llm.openai_compatible_provider import OpenAICompatibleProvider
from astra.logging import setup_logging
from astra.memory.consolidation import MemoryConsolidator
from astra.memory.embeddings import LocalHashEmbedder
from astra.memory.profile_store import ProfileStore
from astra.memory.rag import RagService
from astra.memory.short_term import ShortTermMemory
from astra.memory.vector_store import VectorMemoryStore
from astra.tools.builtin.notes import NotesTool
from astra.tools.builtin.open_app import OpenAppTool
from astra.tools.builtin.reminders import RemindersTool
from astra.tools.builtin.time_tool import TimeTool
from astra.tools.builtin.web_search import WebSearchTool
from astra.tools.executor import ToolExecutor
from astra.tools.registry import ToolRegistry


class Runtime:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.settings.ensure_data_dir()

        # Bus
        self.bus: MemoryBus | RedisBus
        if settings.bus_backend == "redis":
            self.bus = RedisBus(settings.redis_url)
        else:
            self.bus = MemoryBus()

        # Core components
        self.memory = ShortTermMemory(max_messages=40)
        self.embedder = LocalHashEmbedder()
        self.long_term = VectorMemoryStore(settings.memory_db_file, self.embedder)
        self.profile = ProfileStore(settings.memory_db_file)
        self.rag = RagService(
            self.long_term,
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        )
        self.consolidator = MemoryConsolidator(
            self.memory,
            self.long_term,
            self.profile,
            enabled=settings.memory_enabled and settings.consolidation_enabled,
        )
        self.audit = AuditLog(settings.data_dir / "audit.log")
        self.permissions = PermissionManager(
            require_confirmation_for_destructive=settings.require_confirmation_for_destructive
        )

        # Tools
        self.tool_registry = ToolRegistry()
        self.tool_registry.register_many(
            [
                TimeTool(),
                WebSearchTool(searxng_url=settings.searxng_url),
                OpenAppTool(),
                NotesTool(),
                RemindersTool(),
            ]
        )
        self.tool_executor = ToolExecutor(self.tool_registry, self.permissions, self.audit)

        # LLM provider (+ optional fallback on auth/config failure)
        self.provider = self._build_provider(settings)
        if settings.fallback_provider:
            fallback = self._build_provider(settings, override=settings.fallback_provider)
            self.provider = FallbackProvider(self.provider, fallback)

        # Orchestrator
        self.orchestrator = Orchestrator(
            settings=settings,
            provider=self.provider,
            tools=self.tool_executor,
            memory=self.memory,
            bus=self.bus,  # type: ignore[arg-type]
            long_term=self.long_term if settings.memory_enabled else None,
            profile=self.profile if settings.memory_enabled else None,
            rag=self.rag if settings.memory_enabled and settings.rag_enabled else None,
            consolidator=self.consolidator,
        )

    def _build_provider(self, settings: Settings, override: str | None = None) -> LLMProvider:
        provider_name = override or settings.llm_provider
        if provider_name == "ollama":
            return OllamaProvider(
                base_url=settings.ollama_base_url,
                default_model=settings.ollama_model,
                timeout_seconds=settings.llm_timeout_seconds,
            )
        if provider_name == "openai-compatible":
            return OpenAICompatibleProvider(
                base_url=settings.openai_base_url,
                api_key=settings.openai_api_key,
                default_model=settings.openai_model,
                timeout_seconds=settings.llm_timeout_seconds,
            )
        return AnthropicProvider(
            api_key=settings.anthropic_api_key,
            default_model=settings.anthropic_model,
            timeout_seconds=settings.llm_timeout_seconds,
            base_url=settings.anthropic_base_url or None,
        )

    def new_session_id(self) -> str:
        return str(uuid4())

    async def close(self) -> None:
        close = getattr(self.bus, "close", None)
        if close is not None:
            await close()


def build_runtime() -> Runtime:
    settings = get_settings()
    setup_logging(settings)
    return Runtime(settings)
