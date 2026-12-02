"""Health, readiness, metrics. Spec §10."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import get_pipeline
from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    return {"status": "ok", "pipeline_version": get_settings().pipeline_version}


@router.get("/ready")
def ready():
    p = get_pipeline()
    return {"ready": p.retriever is not None, "chunks": len(p.chunks), "bundles": len(p.bundles)}


@router.get("/metrics")
def metrics():
    p = get_pipeline()
    return {
        "chunks": len(p.chunks),
        "bundles": len(p.bundles),
        "embedding_mode": getattr(p.retriever.store, "mode", "uninitialized") if p.retriever else "uninitialized",
        "openai_live": get_settings().openai_live,
    }
