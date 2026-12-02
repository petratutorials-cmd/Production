"""Chunk + embedding persistence and pgvector KNN search. Spec §8/§9.

This is the production dense lane: `knn()` runs a pgvector cosine search with metadata filters,
replacing the in-memory VectorStore.sims — same semantics, durable + scalable.
"""
from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.core.models import BundleManifest, Chunk
from app.database.models import ChunkRow, CrossLinkRow


def upsert_chunks(session: Session, chunks: Sequence[Chunk], embeddings: Sequence[list] | None = None) -> int:
    """Insert/update chunks. Skips re-embedding when content_sha + embedding_model unchanged (spec §7)."""
    written = 0
    for i, c in enumerate(chunks):
        existing = session.get(ChunkRow, c.chunk_id)
        emb = embeddings[i] if embeddings is not None else None
        if existing and existing.content_sha == c.content_sha and existing.embedding_model == c.embedding_model:
            continue  # idempotent: unchanged content + model -> no re-embed
        row = existing or ChunkRow(chunk_id=c.chunk_id)
        row.document_id = c.document_id
        row.bundle_id = c.bundle_id
        row.doc_id = c.doc_id
        row.doc_kind = c.doc_kind
        row.audience = c.audience
        row.modality = c.modality
        row.stage = c.stage
        row.page_no = c.page_no
        row.page_id = c.page_id
        row.parent_chunk_id = c.parent_chunk_id
        row.content = c.text
        row.n_tokens = c.n_tokens
        row.content_sha = c.content_sha
        row.embedding_model = c.embedding_model
        row.embedding_version = c.embedding_version
        row.image_uri = c.image_path
        if emb is not None:
            row.embedding = emb
        session.add(row)
        written += 1
    return written


def _vec_literal(values: list) -> str:
    """pgvector text literal, e.g. '[0.1,0.2,...]' — safe to cast to vector/halfvec in SQL."""
    return "[" + ",".join(f"{float(x):.7f}" for x in values) + "]"


def upsert_cross_links(session: Session, bundles: Sequence[BundleManifest]) -> int:
    """Replace each bundle's teacher<->activity cross-links (idempotent per bundle)."""
    written = 0
    for b in bundles:
        session.execute(delete(CrossLinkRow).where(CrossLinkRow.bundle_id == b.bundle_id))
        for cl in b.cross_links:
            session.add(
                CrossLinkRow(
                    bundle_id=b.bundle_id,
                    stage=cl.stage,
                    teacher_chunk_id=cl.teacher,
                    activity_chunk_id=cl.activity,
                )
            )
            written += 1
    return written


def knn(session: Session, query_embedding: list, k: int = 20, filters: dict | None = None) -> list[ChunkRow]:
    """pgvector cosine KNN with optional metadata filters (audience/modality/bundle/stage).

    Casts both sides to halfvec(3072) so the halfvec HNSW index (ix_chunks_embedding_hnsw) is used —
    the `vector` type can't be HNSW-indexed above 2000 dims.
    """
    where = []
    params: dict = {"q": _vec_literal(query_embedding), "k": k}
    for field in ("audience", "modality", "bundle_id", "stage", "doc_kind"):
        if filters and filters.get(field):
            where.append(f"{field} = :{field}")
            params[field] = filters[field]
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    sql = text(
        f"SELECT chunk_id FROM chunks {clause} "
        f"ORDER BY embedding::halfvec(3072) <=> (:q)::halfvec(3072) LIMIT :k"
    )
    ids = [r[0] for r in session.execute(sql, params)]
    rows = session.execute(select(ChunkRow).where(ChunkRow.chunk_id.in_(ids))).scalars().all()
    order = {cid: i for i, cid in enumerate(ids)}
    return sorted(rows, key=lambda r: order.get(r.chunk_id, 1_000_000))
