"""Pluggable cross-encoder reranker. Ported verbatim from notebook §⑧c.

Order: Cohere Rerank (COHERE_API_KEY) -> local sentence-transformers cross-encoder -> dense+lexical
blend stand-in (offline). The reranker is the biggest retrieval-quality lever; swap the backend
without touching callers.
"""
from __future__ import annotations

import numpy as np

from app.core.models import Chunk
from app.retrieval.hybrid_search import tokenize


def rerank(
    query: str,
    cands: list[Chunk],
    top_k: int,
    cohere_api_key: str | None = None,
    dense: np.ndarray | None = None,
    index_by_id: dict | None = None,
) -> tuple[list[tuple[Chunk, float]], str]:
    if cohere_api_key:
        import cohere

        co = cohere.Client(cohere_api_key)
        res = co.rerank(
            model="rerank-3.5",
            query=query,
            documents=[c.text for c in cands],
            top_n=min(top_k, len(cands)),
        )
        return [(cands[x.index], float(x.relevance_score)) for x in res.results], "cohere"

    try:
        from sentence_transformers import CrossEncoder

        scores = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2").predict([(query, c.text) for c in cands])
        order = np.argsort(-np.array(scores))[:top_k]
        return [(cands[i], float(scores[i])) for i in order], "cross-encoder"
    except Exception:  # noqa: BLE001
        qt = set(tokenize(query))
        base = dense if dense is not None else np.zeros(max((index_by_id or {}).values(), default=0) + 1)
        sc = np.array(
            [
                (base[index_by_id[c.chunk_id]] if index_by_id and c.chunk_id in index_by_id else 0.0)
                + 0.25 * len(qt & set(tokenize(c.text))) / (len(qt) + 1)
                for c in cands
            ]
        )
        order = np.argsort(-sc)[:top_k]
        return [(cands[i], float(sc[i])) for i in order], "blend(demo)"
