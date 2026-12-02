"""Embedding model registry — name, dim, version. Spec §7/§12 (embedding versioning).

Pin the embedding model + dimension + a semantic version so chunks record which space they live in
(`embedding_model`, `embedding_version`) and can be re-embedded selectively when it changes.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmbeddingModel:
    name: str
    dim: int
    version: str


REGISTRY = {
    "text-embedding-3-large": EmbeddingModel("text-embedding-3-large", 3072, "oai-3l-v1"),
    "text-embedding-3-small": EmbeddingModel("text-embedding-3-small", 1536, "oai-3s-v1"),
}


def resolve(name: str) -> EmbeddingModel:
    if name not in REGISTRY:
        raise KeyError(f"unknown embedding model {name!r}; register it in model_registry.REGISTRY")
    return REGISTRY[name]
