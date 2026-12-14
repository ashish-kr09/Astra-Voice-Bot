from __future__ import annotations

from typing import Any

import httpx

from astra.tools.base import PermissionTier, ToolContext, ToolResult

try:
    from ddgs import DDGS as _DDGS
except Exception:  # pragma: no cover
    _DDGS = None  # type: ignore[assignment,misc]


class WebSearchTool:
    name = "web_search"
    description = "Search the web for current information and return top results with links."
    permission_tier = PermissionTier.READ_ONLY
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query."},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5},
        },
        "required": ["query"],
        "additionalProperties": False,
    }

    def __init__(self, searxng_url: str = "") -> None:
        self.searxng_url = searxng_url.rstrip("/")

    async def run(self, args: dict[str, Any], ctx: ToolContext) -> ToolResult:
        query = str(args.get("query", "")).strip()
        if not query:
            return ToolResult(ok=False, error="query is required")
        max_results = int(args.get("max_results", 5))
        max_results = max(1, min(10, max_results))

        # Prefer SearXNG if configured (self-hosted/private).
        if self.searxng_url:
            try:
                return await self._search_searxng(query, max_results)
            except Exception as e:  # noqa: BLE001
                # Fall back to DDG.
                fallback_error = str(e)
        else:
            fallback_error = None

        if _DDGS is None:
            msg = "Web search unavailable: ddgs package not installed."
            if fallback_error:
                msg += f" SearXNG error: {fallback_error}"
            return ToolResult(ok=False, error=msg)

        try:
            results: list[dict[str, Any]] = []
            with _DDGS() as ddgs:
                for item in ddgs.text(query, max_results=max_results):
                    results.append(
                        {
                            "title": item.get("title"),
                            "url": item.get("href") or item.get("url"),
                            "snippet": item.get("body") or item.get("snippet"),
                        }
                    )
            return ToolResult(ok=True, output={"query": query, "results": results})
        except Exception as e:  # noqa: BLE001
            msg = f"Web search failed: {e}"
            if fallback_error:
                msg = f"SearXNG failed: {fallback_error}. {msg}"
            return ToolResult(ok=False, error=msg)

    async def _search_searxng(self, query: str, max_results: int) -> ToolResult:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{self.searxng_url}/search",
                params={"q": query, "format": "json"},
            )
            resp.raise_for_status()
            data = resp.json()
        results = []
        for item in (data.get("results") or [])[:max_results]:
            results.append(
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "snippet": item.get("content"),
                }
            )
        return ToolResult(ok=True, output={"query": query, "results": results, "source": "searxng"})
