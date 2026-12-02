"""RAG evaluation harness — the baseline the spec (§14/§16) requires before tuning retrieval.

Metrics over a golden set of {query -> expected bundle/stage}: precision@k, recall@k, MRR, NDCG.
Usage:
    from app.orchestration.pipeline import RagPipeline
    pipe = RagPipeline().build_index(corpus_root)
    report = evaluate(pipe, load_golden("tests/evaluation/golden.json"))
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from app.core.models import RetrievalQuery


def load_golden(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text())


def _hit(chunk_id: str, expect: dict) -> bool:
    ok = True
    if "bundle" in expect:
        ok = ok and expect["bundle"] in chunk_id
    if "stage" in expect:
        ok = ok and f"#{expect['stage']}." in chunk_id or f"#{expect['stage']}" in chunk_id
    return ok


def evaluate(pipeline, golden: list[dict], k: int = 5) -> dict:
    precisions, recalls, rrs, ndcgs = [], [], [], []
    for case in golden:
        res = pipeline.retriever.retrieve(RetrievalQuery(text=case["query"], k=k))
        ranked = [h.chunk_id for h in res.results]
        rels = [1 if _hit(cid, case["expect"]) else 0 for cid in ranked]
        n_rel = max(1, sum(rels))
        precisions.append(sum(rels) / max(1, len(rels)))
        recalls.append(sum(rels) / n_rel)
        rrs.append(next((1 / (i + 1) for i, r in enumerate(rels) if r), 0.0))
        dcg = sum(r / math.log2(i + 2) for i, r in enumerate(rels))
        idcg = sum(1 / math.log2(i + 2) for i in range(min(n_rel, len(rels)))) or 1.0
        ndcgs.append(dcg / idcg)

    n = max(1, len(golden))
    return {
        "n": len(golden),
        "k": k,
        f"precision@{k}": round(sum(precisions) / n, 3),
        f"recall@{k}": round(sum(recalls) / n, 3),
        "mrr": round(sum(rrs) / n, 3),
        f"ndcg@{k}": round(sum(ndcgs) / n, 3),
    }
