"""Retrieval endpoints. Spec §10."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.api.dependencies import get_pipeline
from app.api.schemas.api_models import SearchRequest
from app.core.models import RetrievalQuery, RetrievalResult

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


def _query(body: SearchRequest) -> RetrievalQuery:
    return RetrievalQuery(
        text=body.text, k=body.k, audience=body.audience, modality=body.modality,
        bundle_id=body.bundle_id, stage=body.stage,
    )


@router.post("/search", response_model=RetrievalResult)
def search(body: SearchRequest):
    p = get_pipeline()
    if not p.retriever:
        raise HTTPException(status_code=409, detail="index not built; POST /documents/ingest first")
    hits = p.retriever.search(_query(body))
    return RetrievalResult(query=body.text, mode="dense", results=hits, expanded=[])


@router.post("/hybrid-search", response_model=RetrievalResult)
def hybrid_search(body: SearchRequest):
    p = get_pipeline()
    if not p.retriever:
        raise HTTPException(status_code=409, detail="index not built; POST /documents/ingest first")
    return p.retriever.retrieve(_query(body))
