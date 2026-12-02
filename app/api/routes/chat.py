"""Chat (grounded QA) + lesson generation endpoints. Spec §9/§10.

Chat retrieves grounded context and answers with citations; it explicitly reports insufficient
evidence rather than inventing an answer. Lesson generation returns a section-bound GeneratedLesson.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.api.dependencies import get_pipeline
from app.api.schemas.api_models import ChatRequest, ChatResponse, Citation, GenerateRequest, GenerateResponse
from app.core.models import LessonRequest, RetrievalQuery

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    p = get_pipeline()
    if not p.retriever:
        raise HTTPException(status_code=409, detail="index not built; POST /documents/ingest first")
    result = p.retriever.retrieve(
        RetrievalQuery(text=body.query, k=body.k, audience=body.audience, bundle_id=body.bundle_id)
    )
    text_hits = [h for h in result.results if h.modality in ("text", "table")]
    insufficient = len(text_hits) == 0
    citations = [
        Citation(chunk_id=h.chunk_id, source_file=h.source_file, stage=h.stage, doc_kind=h.doc_kind, preview=h.preview)
        for h in text_hits
    ]
    if insufficient:
        answer = "I don't have enough grounded evidence in the indexed lessons to answer that."
    else:
        # Deterministic grounded synthesis (LLM synthesis is a pluggable upgrade; see generation module).
        answer = "Based on the lessons:\n" + "\n".join(f"- {h.preview} [{h.chunk_id}]" for h in text_hits[: body.k])
    return ChatResponse(answer=answer, citations=citations, retrieval=result, insufficient_evidence=insufficient)


@router.post("/lessons/generate", response_model=GenerateResponse)
def generate(body: GenerateRequest):
    p = get_pipeline()
    if not p.retriever:
        raise HTTPException(status_code=409, detail="index not built; POST /documents/ingest first")
    lesson = p.generate(LessonRequest(story_prompt=body.story_prompt, new_slug=body.new_slug))
    return GenerateResponse(lesson=lesson)
