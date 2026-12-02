"""Retrieval engine: hybrid -> rerank -> page + cross-link expansion. Ports notebook §⑧/⑧b/⑧c.

Composes the dense lane (VectorStore), sparse lane (BM25), reranker, and the two expansions that keep
results sectional (page-mates bring the diagram; cross-links bring the other audience's beat).
"""
from __future__ import annotations

import numpy as np

from app.core.config import Settings
from app.core.models import Chunk, RetrievalQuery, RetrievalResult, RetrievedChunk
from app.embeddings.embedding_service import VectorStore
from app.retrieval.hybrid_search import BM25, rrf_fuse
from app.retrieval.reranker import rerank
from app.retrieval.vector_search import passes, to_retrieved


class Retriever:
    def __init__(self, chunks: list[Chunk], store: VectorStore, bundles: dict, settings: Settings):
        self.chunks = chunks
        self.store = store
        self.settings = settings
        self.bm25 = BM25([c.text for c in chunks])
        self.index_by_id = {c.chunk_id: i for i, c in enumerate(chunks)}
        self.chunk_by_id = {c.chunk_id: c for c in chunks}
        self.linked_stages = {
            (b.bundle_id, cl.stage) for b in bundles.values() for cl in (b.cross_links or [])
        }

    # ---- simple dense search + guardrails (notebook §⑧) ----
    def search(self, q: RetrievalQuery) -> list[RetrievedChunk]:
        sims = self.store.sims(q.text)
        order = np.argsort(-sims)
        hits: list[RetrievedChunk] = []
        for i in order:
            c = self.chunks[i]
            if not passes(c, q):
                continue
            hits.append(to_retrieved(c, sims[i], "dense"))
            if len(hits) >= q.k:
                break
        return hits

    # ---- full pipeline (notebook §⑧c) ----
    def retrieve(self, q: RetrievalQuery) -> RetrievalResult:
        dvec = self.store.sims(q.text)
        fused = rrf_fuse(dvec, self.bm25.scores(q.text), self.settings.rrf_k)
        idx = [i for i, c in enumerate(self.chunks) if passes(c, q)]
        cand = [self.chunks[i] for i in sorted(idx, key=lambda i: -fused[i])[: self.settings.retrieval_pool]]
        reranked, rmode = rerank(
            q.text, cand, q.k, self.settings.cohere_api_key, dense=dvec, index_by_id=self.index_by_id
        )
        primary = [to_retrieved(c, s, f"hybrid+{rmode}") for c, s in reranked]
        seen = {p.chunk_id for p in primary}
        expanded: list[RetrievedChunk] = []
        for c, _ in reranked:
            for m in self._page_mates(c):
                if m.chunk_id not in seen:
                    expanded.append(to_retrieved(m, 0.0, "page"))
                    seen.add(m.chunk_id)
            for x in self._cross(c):
                if x.chunk_id not in seen:
                    expanded.append(to_retrieved(x, 0.0, "cross_link"))
                    seen.add(x.chunk_id)
        return RetrievalResult(
            query=q.text, mode=f"{self.store.mode}+bm25 -> {rmode}", results=primary, expanded=expanded
        )

    def _page_mates(self, c: Chunk) -> list[Chunk]:
        return [x for x in self.chunks if x.page_id == c.page_id and x.chunk_id != c.chunk_id]

    def _cross(self, c: Chunk) -> list[Chunk]:
        if (c.bundle_id, c.stage) in self.linked_stages:
            return [
                x
                for x in self.chunks
                if x.bundle_id == c.bundle_id and x.stage == c.stage and x.doc_kind != c.doc_kind and x.modality == "text"
            ]
        return []
