from __future__ import annotations

from dataclasses import dataclass

from astra.config import Settings


@dataclass
class RouterDecision:
    model: str
    reason: str


class ModelRouter:
    """Simple heuristic router: fast model for small/simple turns, strong for complex ones."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def choose(self, text: str, *, has_tools: bool = True) -> RouterDecision:
        t = text.strip().lower()
        strong_signals = [
            "plan",
            "multi-step",
            "step by step",
            "analyze",
            "debug",
            "refactor",
            "architect",
            "compare",
            "why",
            "explain",
            "summarize this",
            "code",
            "calendar",
            "email",
            "schedule",
        ]
        is_long = len(t) > 280 or t.count("\n") > 2
        is_complex = is_long or any(s in t for s in strong_signals)

        if self.settings.llm_provider == "ollama":
            return RouterDecision(model=self.settings.ollama_model, reason="ollama-default")

        if is_complex:
            return RouterDecision(model=self.settings.anthropic_model, reason="complex-or-long")
        return RouterDecision(model=self.settings.anthropic_fast_model, reason="simple")
