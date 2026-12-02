"""API request/response contracts (Pydantic). Reuses core models where possible."""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.models import GeneratedLesson, RetrievalResult


class IngestRequest(BaseModel):
    corpus_root: str = Field(description="Local path or gs:// root containing Lessons/<lesson>/*.pdf")


class IngestResponse(BaseModel):
    chunks: int
    bundles: int
    mode: str


class SearchRequest(BaseModel):
    text: str = Field(min_length=3)
    k: int = Field(5, ge=1, le=20)
    audience: str | None = None
    modality: str | None = None
    bundle_id: str | None = None
    stage: str | None = None
    hybrid: bool = True


class Citation(BaseModel):
    chunk_id: str
    source_file: str
    stage: str
    doc_kind: str
    preview: str


class ChatRequest(BaseModel):
    query: str = Field(min_length=3)
    k: int = Field(5, ge=1, le=20)
    audience: str | None = None
    bundle_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    retrieval: RetrievalResult
    insufficient_evidence: bool


class GenerateRequest(BaseModel):
    story_prompt: str = Field(min_length=10)
    new_slug: str = Field(pattern=r"^[a-z0-9-]+$")


class GenerateResponse(BaseModel):
    lesson: GeneratedLesson
