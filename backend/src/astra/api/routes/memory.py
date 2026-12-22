from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from astra.services.runtime import Runtime

router = APIRouter()


class ProfileUpdate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    value: str = Field(min_length=1)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: str = Field(default="user", max_length=100)


class DocumentText(BaseModel):
    source: str = Field(min_length=1, max_length=500)
    text: str = Field(min_length=1)


class DocumentPath(BaseModel):
    path: str = Field(min_length=1)
    recursive: bool = False


def _runtime() -> Runtime:
    return router.runtime  # type: ignore[attr-defined]


def _allowed_roots(runtime: Runtime) -> list[Path]:
    roots = [runtime.settings.documents_path, runtime.settings.data_dir]
    if runtime.settings.memory_db_path:
        roots.append(Path(runtime.settings.memory_db_path).parent)
    return [root.resolve() for root in roots]


def _safe_document_path(runtime: Runtime, raw: str) -> Path:
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = runtime.settings.documents_path / candidate
    resolved = candidate.resolve()
    for root in _allowed_roots(runtime):
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue
    raise HTTPException(
        status_code=400,
        detail="path must be inside ASTRA_DOCUMENTS_DIR or ASTRA_DATA_DIR",
    )


@router.get("/memory/sessions")
async def memory_sessions() -> dict[str, object]:
    runtime = _runtime()
    return {"sessions": runtime.memory.sessions()}


@router.get("/memory/search")
async def search_memory(
    q: str = "",
    limit: int = 10,
    scope: Literal["all", "conversation", "document", "profile"] = "all",
) -> dict[str, object]:
    runtime = _runtime()
    limit = max(1, min(50, limit))
    results: list[dict[str, Any]] = []

    if scope in ("all", "conversation"):
        items = await runtime.long_term.search(
            q,
            limit,
            source="conversation" if scope == "conversation" else None,
        )
        results.extend({"kind": "memory", **item.to_dict()} for item in items)

    if scope in ("all", "document"):
        chunks = await runtime.rag.query(q, limit)
        results.extend({"kind": "document", **chunk.to_dict()} for chunk in chunks)

    if scope in ("all", "profile"):
        facts = await runtime.profile.search(q, limit)
        results.extend({"kind": "profile", **fact.to_dict()} for fact in facts)

    return {"query": q, "scope": scope, "results": results}


@router.get("/memory/long-term")
async def list_long_term(
    limit: int = 50,
    source: str | None = None,
    query: str | None = None,
) -> dict[str, object]:
    runtime = _runtime()
    limit = max(1, min(200, limit))
    if query:
        items = await runtime.long_term.search(query, limit, source=source)
    else:
        items = await runtime.long_term.list_items(limit, source=source)
    return {
        "items": [item.to_dict() for item in items],
        "count": await runtime.long_term.count(source=source),
    }


@router.delete("/memory/long-term/{item_id}")
async def delete_long_term(item_id: str) -> dict[str, object]:
    runtime = _runtime()
    deleted = await runtime.long_term.delete(item_id)
    return {"deleted": deleted, "id": item_id}


@router.get("/memory/profile")
async def list_profile() -> dict[str, object]:
    runtime = _runtime()
    facts = await runtime.profile.all_facts()
    return {"facts": [fact.to_dict() for fact in facts]}


@router.put("/memory/profile")
async def update_profile(update: ProfileUpdate) -> dict[str, object]:
    runtime = _runtime()
    try:
        await runtime.profile.set(
            update.key,
            update.value,
            confidence=update.confidence,
            source=update.source,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    fact = await runtime.profile.get_fact(update.key)
    return {"fact": fact.to_dict() if fact else None}


@router.delete("/memory/profile/{key}")
async def delete_profile(key: str) -> dict[str, object]:
    runtime = _runtime()
    return {"deleted": await runtime.profile.delete(key), "key": key}


@router.get("/memory/documents")
async def list_documents() -> dict[str, object]:
    runtime = _runtime()
    documents = await runtime.rag.list_documents()
    return {"documents": documents, "config": runtime.rag.describe()}


@router.post("/memory/documents/text")
async def ingest_document_text(payload: DocumentText) -> dict[str, object]:
    runtime = _runtime()
    try:
        chunks = await runtime.rag.ingest_text(payload.text, payload.source)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"source": payload.source.strip(), "chunks": chunks}


@router.post("/memory/documents/ingest")
async def ingest_document_path(payload: DocumentPath) -> dict[str, object]:
    runtime = _runtime()
    target = _safe_document_path(runtime, payload.path)
    try:
        if target.is_dir():
            results = await runtime.rag.ingest_directory(target)
            return {"directory": str(target), "documents": results}
        chunks = await runtime.rag.ingest_path(target)
        return {"source": str(target), "chunks": chunks}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except NotADirectoryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/memory/documents/{source:path}")
async def delete_document(source: str) -> dict[str, object]:
    runtime = _runtime()
    try:
        deleted = await runtime.rag.delete_document(source)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"deleted": deleted, "source": source}


@router.post("/memory/consolidate")
async def consolidate_memory() -> dict[str, object]:
    runtime = _runtime()
    return {"counts": await runtime.consolidator.run()}


@router.get("/memory/{session_id}")
async def memory_session(session_id: str) -> dict[str, object]:
    runtime = _runtime()
    messages = runtime.memory.get(session_id)
    return {
        "session_id": session_id,
        "messages": [
            {
                "role": m.role,
                "content": m.content,
                "name": m.name,
                "tool_call_id": m.tool_call_id,
                "tool_calls": [
                    {"id": tc.id, "name": tc.name, "arguments": tc.arguments} for tc in m.tool_calls
                ],
            }
            for m in messages
        ],
    }


@router.delete("/memory/{session_id}")
async def clear_memory(session_id: str) -> dict[str, object]:
    runtime = _runtime()
    runtime.memory.clear(session_id)
    return {"cleared": session_id}
