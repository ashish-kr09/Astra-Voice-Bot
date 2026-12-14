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
    }
