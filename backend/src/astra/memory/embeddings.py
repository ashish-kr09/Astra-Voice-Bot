"""Local embedding implementation used by long-term memory and document RAG.

The default embedder is deterministic, dependency-free, and runs fully offline. It
uses hashed word, bigram, and character-trigram features with L2 normalization.
This gives stable lexical recall without an API key or a model download. Any
implementation of :class:`Embedder` can be swapped in later without changing the
store or orchestrator.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Protocol, runtime_checkable

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)?")
DEFAULT_DIMENSION = 384


@runtime_checkable
class Embedder(Protocol):
    """Minimal embedding contract used by memory services."""

    dimension: int

    async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_one(self, text: str) -> list[float]: ...


class LocalHashEmbedder:
    """Deterministic offline embedder with fixed-width vectors."""

    def __init__(self, dimension: int = DEFAULT_DIMENSION) -> None:
        if dimension < 8:
            raise ValueError("embedding dimension must be at least 8")
        self.dimension = dimension

    def _features(self, text: str) -> list[str]:
        words = _TOKEN_RE.findall(text.lower())
        features = list(words)
        features.extend(f"{left}_{right}" for left, right in zip(words, words[1:], strict=False))
        for word in words:
            if len(word) >= 4:
                features.extend(f"#{word[i : i + 3]}" for i in range(len(word) - 2))
        return features

    def _vectorize(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for feature in self._features(text):
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            value = int.from_bytes(digest, "big")
            vector[value % self.dimension] += 1.0 if value & 1 else -1.0

        norm = math.sqrt(sum(component * component for component in vector))
        if norm == 0.0:
            return vector
        return [component / norm for component in vector]

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vectorize(text) for text in texts]

    async def embed_one(self, text: str) -> list[float]:
        return self._vectorize(text)


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    """Return cosine similarity, or 0.0 when vectors are empty or incompatible."""

    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=False))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)
