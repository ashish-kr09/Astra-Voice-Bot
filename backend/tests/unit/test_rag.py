from __future__ import annotations

from pathlib import Path

from astra.memory.embeddings import LocalHashEmbedder
from astra.memory.rag import RagService, chunk_text
from astra.memory.vector_store import VectorMemoryStore


def test_chunk_text_respects_overlap() -> None:
    text = "Astra is a local AI assistant. " * 40
    chunks = chunk_text(text, chunk_size=80, overlap=20)
    assert len(chunks) > 1
    assert all(len(chunk) <= 80 for chunk in chunks)
    # Overlap means consecutive chunks share some trailing/leading words.
    assert chunks[0].split()[-1] in chunks[1]


async def test_ingest_query_and_delete_document(tmp_path: Path) -> None:
    store = VectorMemoryStore(tmp_path / "memory.db", LocalHashEmbedder(dimension=128))
    rag = RagService(store, chunk_size=120, chunk_overlap=20)
    doc = tmp_path / "notes.md"
    doc.write_text(
        "Project Astra supports reminders and notes.\n\n"
        "The voice pipeline will use wake word, VAD, STT, and TTS.",
        encoding="utf-8",
    )

    chunks = await rag.ingest_path(doc)
    assert chunks >= 1

    results = await rag.query("How does Astra handle reminders?", limit=3)
    assert results
    assert any("reminders" in chunk.text.lower() for chunk in results)
    assert results[0].source == str(doc)

    docs = await rag.list_documents()
    assert docs[0]["source"] == str(doc)
    assert docs[0]["chunks"] == chunks

    deleted = await rag.delete_document(str(doc))
    assert deleted == chunks
    assert await rag.list_documents() == []
