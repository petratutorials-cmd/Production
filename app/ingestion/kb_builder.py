"""Headless knowledge-base builder.

Builds the index (parse -> caption -> chunk -> bundle -> embed) and, when asked, persists it to
Cloud SQL / pgvector so the KB is durable and shared (no Streamlit, no in-memory-only run).

Persistence requires real OpenAI embeddings — the TF-IDF offline fallback produces sparse vectors
that don't belong in a fixed-width pgvector column.
"""
from __future__ import annotations

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.orchestration.pipeline import RagPipeline

log = get_logger("kb_builder")


def persist_pipeline(pipeline: RagPipeline, settings: Settings) -> dict:
    """Write a built pipeline's documents, chunks(+embeddings) and cross-links to the database."""
    store = pipeline.store
    if store is None:
        raise RuntimeError("pipeline has no vector store — call build_index() first")
    if store.mode != "openai":
        raise RuntimeError(
            "DB persistence needs OpenAI embeddings; set CHATTERBOX_OPENAI_API_KEY "
            "(TF-IDF vectors can't be stored in a pgvector(3072) column)"
        )

    # store.matrix rows are L2-normalized 3072-d vectors, aligned 1:1 with pipeline.chunks.
    embeddings = [store.matrix[i].tolist() for i in range(store.matrix.shape[0])]

    from app.database.connection import get_session
    from app.database.repositories.chunk_repository import upsert_chunks, upsert_cross_links
    from app.database.repositories.document_repository import upsert_documents

    with get_session() as session:
        ndoc = upsert_documents(session, pipeline.docrefs)
        nchunk = upsert_chunks(session, pipeline.chunks, embeddings)
        nlink = upsert_cross_links(session, list(pipeline.bundles.values()))

    result = {"documents": ndoc, "chunks": nchunk, "cross_links": nlink}
    log.info("persisted to DB: %s", result)
    return result


def build_knowledge_base(
    corpus_root: str,
    settings: Settings | None = None,
    index_dir: str = "_index",
    persist: bool = True,
) -> tuple[RagPipeline, dict]:
    """Build the KB from a local or gs:// corpus; optionally persist it to Cloud SQL/pgvector."""
    settings = settings or get_settings()
    pipeline = RagPipeline(settings, index_dir=index_dir).build_index(corpus_root)
    summary: dict = {
        "chunks": len(pipeline.chunks),
        "bundles": len(pipeline.bundles),
        "documents": len(pipeline.docrefs),
        "mode": pipeline.store.mode if pipeline.store else "none",
    }
    if persist:
        summary["persisted"] = persist_pipeline(pipeline, settings)
    return pipeline, summary
