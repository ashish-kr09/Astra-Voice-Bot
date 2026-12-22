"""Document ingestion, chunking, and retrieval-augmented generation support."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from astra.memory.vector_store import MemoryItem, VectorMemoryStore

DOCUMENT_SOURCE_PREFIX = "rag:"
SUPPORTED_SUFFIXES = {".txt", ".md", ".markdown", ".json", ".csv", ".log"}


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    """Split text into overlapping chunks on word boundaries."""

    clean = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not clean:
        return []
    if chunk_size < 1:
        raise ValueError("chunk_size must be positive")
    overlap = max(0, min(overlap, chunk_size - 1))
    if len(clean) <= chunk_size:
        return [clean]

    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(start + chunk_size, len(clean))
        if end < len(clean):
            split_floor = start + max(1, chunk_size // 2)
            split = clean.rfind(" ", split_floor, end)
            if split > start:
                end = split

        chunk = clean[start:end].strip()
        if chunk and (not chunks or chunk != chunks[-1]):
            chunks.append(chunk)
        if end >= len(clean):
            break

        next_start = max(end - overlap, start + 1)
        word_boundary = clean.find(" ", next_start, end)
        if word_boundary != -1:
            next_start = word_boundary + 1
        start = next_start
    return chunks


@dataclass
class RagChunk:
    id: str
    source: str
    text: str
    score: float = 0.0
    chunk_index: int = 0
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "text": self.text,
            "score": round(self.score, 6),
            "chunk_index": self.chunk_index,
            "created_at": self.created_at,
        }


class RagService:
    """Chunk text documents, persist them as vectors, and retrieve relevant chunks."""

    def __init__(
        self,
        store: VectorMemoryStore,
        *,
        chunk_size: int = 800,
        chunk_overlap: int = 120,
    ) -> None:
        self.store = store
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @staticmethod
    def _source_key(source: str) -> str:
        clean = source.strip()
        if not clean:
            raise ValueError("document source must not be empty")
        return clean

    @staticmethod
    def _chunk_id(source: str, chunk_index: int, chunk: str) -> str:
        digest = hashlib.sha256(f"{source}\n{chunk_index}\n{chunk}".encode()).hexdigest()
        return f"doc-{digest}"

    async def ingest_text(
        self,
        text: str,
        source: str,
        *,
        replace: bool = True,
    ) -> int:
        document = self._source_key(source)
        store_source = f"{DOCUMENT_SOURCE_PREFIX}{document}"
        if replace:
            await self.store.clear_source(store_source)

        chunks = chunk_text(text, self.chunk_size, self.chunk_overlap)
        items = [
            MemoryItem(
                id=self._chunk_id(document, index, chunk),
                text=chunk,
                metadata={
                    "document": document,
                    "chunk_index": index,
                    "source_type": "text",
                },
                source=store_source,
            )
            for index, chunk in enumerate(chunks)
        ]
        await self.store.add_many(items)
        return len(items)

    async def ingest_path(self, path: str | Path) -> int:
        target = Path(path)
        if target.suffix.lower() not in SUPPORTED_SUFFIXES:
            supported = ", ".join(sorted(SUPPORTED_SUFFIXES))
            raise ValueError(f"unsupported document type '{target.suffix}'; supported: {supported}")
        if not await asyncio.to_thread(target.is_file):
            raise FileNotFoundError(f"document not found: {target}")
        text = await asyncio.to_thread(
            target.read_text,
            encoding="utf-8",
            errors="replace",
        )
        return await self.ingest_text(text, str(target))

    async def ingest_directory(self, path: str | Path) -> dict[str, int]:
        directory = Path(path)
        if not await asyncio.to_thread(directory.is_dir):
            raise NotADirectoryError(f"document directory not found: {directory}")
        targets = await asyncio.to_thread(lambda: sorted(directory.rglob("*")))
        results: dict[str, int] = {}
        for target in targets:
            if target.suffix.lower() in SUPPORTED_SUFFIXES and await asyncio.to_thread(
                target.is_file
            ):
                results[str(target)] = await self.ingest_path(target)
        return results

    async def query(self, question: str, limit: int = 5) -> list[RagChunk]:
        items = await self.store.search(
            question,
            limit,
            source_prefix=DOCUMENT_SOURCE_PREFIX,
        )
        chunks: list[RagChunk] = []
        for item in items:
            chunks.append(
                RagChunk(
                    id=item.id,
                    source=str(item.metadata.get("document", item.source)),
                    text=item.text,
                    score=item.score,
                    chunk_index=int(item.metadata.get("chunk_index", 0)),
                    created_at=item.created_at,
                )
            )
        return chunks

    async def list_documents(self) -> list[dict[str, Any]]:
        items = await self.store.list_items(
            limit=10000,
            source_prefix=DOCUMENT_SOURCE_PREFIX,
        )
        documents: dict[str, dict[str, Any]] = {}
        for item in items:
            source = str(item.metadata.get("document", item.source))
            entry = documents.setdefault(
                source,
                {"source": source, "chunks": 0, "updated_at": item.created_at},
            )
            entry["chunks"] = int(entry["chunks"]) + 1
            if item.created_at > str(entry["updated_at"]):
                entry["updated_at"] = item.created_at
        return sorted(documents.values(), key=lambda doc: str(doc["source"]))

    async def delete_document(self, source: str) -> int:
        return await self.store.clear_source(f"{DOCUMENT_SOURCE_PREFIX}{self._source_key(source)}")

    async def document_count(self) -> int:
        return len(await self.list_documents())

    def describe(self) -> dict[str, Any]:
        return {
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "supported_suffixes": sorted(SUPPORTED_SUFFIXES),
            "store_schema_version": 1,
        }

    def to_json(self) -> str:
        return json.dumps(self.describe(), sort_keys=True)
