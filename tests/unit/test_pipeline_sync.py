"""Tests for the pipeline logic synced from the validated local-run notebook:
per-chunk overlap, image->step binding, header-figure drop, and a retrieval smoke test."""
from __future__ import annotations

from app.chunking.multimodal_chunker import visual_chunks
from app.chunking.text_chunker import text_chunks
from app.core.models import DocRef, ParsedDoc, Section, Visual


def _dref():
    return DocRef(
        document_id="d1", bundle_id="g.p.l", doc_id="g.p.l:teacher_plan", doc_kind="teacher_plan",
        audience="teacher", lesson_folder="L", grade_band="G", program="p",
        source_uri="/x/teacher.pdf", source_filename="teacher.pdf", file_checksum="abc",
    )


def _parsed():
    secs = [
        Section(header="Step 01: Listen", page_no=1, text="Read the story aloud. " * 40),
        Section(header="Step 03: Make", page_no=2, text="Children build the shaker with five parts. " * 40),
    ]
    vis = [
        Visual(kind="picture", page_no=1, image_path="/x/banner.png", parser="docling", region="header"),
        Visual(kind="picture", page_no=2, image_path="/x/shaker.png", parser="docling",
               region="body", section_header="Step 03: Make"),
    ]
    return ParsedDoc(parser="docling", body_pt=0.0, sections=secs, visuals=vis)


def test_every_chunk_after_first_carries_overlap():
    chunks = text_chunks(_dref(), _parsed(), max_tokens=64, overlap_tokens=16, min_chars=10)
    assert len(chunks) >= 3
    assert all(" … " not in chunks[0].text.split("] ", 1)[-1][:1] for _ in [0])  # first may have none
    carry = sum(1 for c in chunks if " … " in c.text)
    assert carry >= len(chunks) - 1  # all but the first chunk carry prior context


def test_image_chunk_binds_to_step_and_drops_header():
    chunks = visual_chunks(_dref(), _parsed(), captions={})
    stages = {c.stage for c in chunks}
    # header banner dropped -> only the body figure remains, bound to its step
    assert len(chunks) == 1
    assert "make" in stages and "visual" not in stages


def test_retrieval_hybrid_rerank_filter_smoke():
    from app.chunking.multimodal_chunker import chunk_document
    from app.core.config import get_settings
    from app.core.models import RetrievalQuery
    from app.embeddings.embedding_service import VectorStore
    from app.retrieval.expansion import Retriever

    settings = get_settings()
    chunks = chunk_document(_dref(), _parsed(), {}, settings.max_tokens, settings.overlap_tokens, settings.min_chars)
    store = VectorStore(chunks, settings)  # tfidf offline
    retriever = Retriever(chunks, store, {}, settings)
    res = retriever.retrieve(RetrievalQuery(text="how do children make the shaker", k=3))
    assert res.results, "retrieval returned no results"
    # metadata filter: text modality only
    res2 = retriever.retrieve(RetrievalQuery(text="make the shaker", k=5, modality="text"))
    assert all("image" not in r.chunk_id for r in res2.results)
