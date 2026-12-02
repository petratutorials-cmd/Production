"""Shared API dependencies: a lazily-built, process-local pipeline singleton.

In production the pipeline is pgvector-backed and shared; here it's an in-memory index built from
CHATTERBOX_CORPUS_ROOT on first use (or via POST /documents/ingest).
"""
from __future__ import annotations

import os
from threading import Lock

from app.core.config import get_settings
from app.orchestration.pipeline import RagPipeline

_pipeline: RagPipeline | None = None
_lock = Lock()


def get_pipeline() -> RagPipeline:
    global _pipeline
    with _lock:
        if _pipeline is None:
            _pipeline = RagPipeline(get_settings(), index_dir=os.getenv("CHATTERBOX_INDEX_DIR", "_index"))
            root = os.getenv("CHATTERBOX_CORPUS_ROOT")
            if root:
                _pipeline.build_index(root)
        return _pipeline


def rebuild_pipeline(corpus_root: str) -> RagPipeline:
    global _pipeline
    with _lock:
        _pipeline = RagPipeline(get_settings(), index_dir=os.getenv("CHATTERBOX_INDEX_DIR", "_index"))
        _pipeline.build_index(corpus_root)
        return _pipeline
