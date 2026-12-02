"""Offline guards for the headless KB builder (no DB, no OpenAI key needed)."""
from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.ingestion.kb_builder import persist_pipeline


class _Store:
    def __init__(self, mode):
        self.mode = mode
        self.matrix = None


class _Pipe:
    def __init__(self, store):
        self.store = store
        self.docrefs: list = []
        self.chunks: list = []
        self.bundles: dict = {}


def test_persist_refuses_without_store():
    with pytest.raises(RuntimeError, match="build_index"):
        persist_pipeline(_Pipe(None), get_settings())


def test_persist_refuses_tfidf_vectors():
    # DB persistence must require real OpenAI embeddings, not the sparse TF-IDF fallback.
    with pytest.raises(RuntimeError, match="OpenAI"):
        persist_pipeline(_Pipe(_Store("tfidf")), get_settings())
