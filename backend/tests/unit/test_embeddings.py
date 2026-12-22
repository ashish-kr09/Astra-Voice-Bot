from __future__ import annotations

import math

from astra.memory.embeddings import LocalHashEmbedder, cosine_similarity


async def test_embedder_is_deterministic_and_normalized() -> None:
    embedder = LocalHashEmbedder(dimension=64)
    first = await embedder.embed_one("Astra remembers Ashish likes masala chai")
    second = await embedder.embed_one("Astra remembers Ashish likes masala chai")

    assert first == second
    assert len(first) == 64
    assert math.isclose(sum(value * value for value in first), 1.0, abs_tol=1e-6)


async def test_similar_text_scores_higher_than_unrelated_text() -> None:
    embedder = LocalHashEmbedder(dimension=128)
    base = await embedder.embed_one("Astra remembers Ashish likes masala chai")
    similar = await embedder.embed_one("Astra remembers Ashish loves masala chai today")
    unrelated = await embedder.embed_one("The train schedule was delayed by heavy rain")

    assert cosine_similarity(base, similar) > cosine_similarity(base, unrelated)


async def test_empty_text_produces_zero_vector() -> None:
    embedder = LocalHashEmbedder(dimension=32)
    vector = await embedder.embed_one("   ")

    assert vector == [0.0] * 32
    assert cosine_similarity(vector, vector) == 0.0


def test_cosine_similarity_handles_incompatible_vectors() -> None:
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0, 0.0]) == 0.0
