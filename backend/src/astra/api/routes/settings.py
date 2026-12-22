from __future__ import annotations

from fastapi import APIRouter

from astra.services.runtime import Runtime

router = APIRouter()


@router.get("/settings")
async def get_settings() -> dict[str, object]:
    runtime: Runtime = router.runtime  # type: ignore[attr-defined]
    s = runtime.settings
    return {
        "assistant_name": s.assistant_name,
        "user_name": s.user_name,
        "llm_provider": s.llm_provider,
        "privacy_mode": s.privacy_mode,
        "bus_backend": s.bus_backend,
        "model": s.anthropic_model if s.llm_provider == "anthropic" else s.ollama_model,
        "fast_model": s.anthropic_fast_model if s.llm_provider == "anthropic" else s.ollama_model,
        "llm_temperature": s.llm_temperature,
        "llm_max_tokens": s.llm_max_tokens,
        "context_token_budget": s.context_token_budget,
        "persona_tone": s.persona_tone,
        "persona_instructions": s.persona_instructions,
        "reply_language": s.reply_language,
        "anthropic_key_configured": bool(s.anthropic_api_key),
        "openai_model": s.openai_model or None,
        "fallback_provider": s.fallback_provider or None,
        "memory_enabled": s.memory_enabled,
        "rag_enabled": s.rag_enabled,
    }
