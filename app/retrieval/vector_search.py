"""Dense vector search + metadata guardrail filters. Ported from notebook §⑧.

In production the dense lane is a pgvector KNN query; here it runs over the in-memory VectorStore so
the same filtering/guardrail semantics are testable. `passes()` is the guardrail (audience/modality/
bundle/stage).
"""
from __future__ import annotations

from pathlib import Path

from app.core.models import Chunk, RetrievalQuery, RetrievedChunk


def passes(c: Chunk, q: RetrievalQuery) -> bool:
    return not (
        (q.audience and c.audience != q.audience)
        or (q.modality and c.modality != q.modality)
        or (q.bundle_id and c.bundle_id != q.bundle_id)
        or (q.stage and c.stage != q.stage)
    )


def to_retrieved(c: Chunk, score: float, via: str) -> RetrievedChunk:
    return RetrievedChunk(
        score=round(float(score), 3),
        via=via,
        chunk_id=c.chunk_id,
        doc_kind=c.doc_kind,
        stage=c.stage,
        modality=c.modality,
        source_file=Path(c.source_path).name,
        preview=c.text[:90],
    )
