"""Unit tests for the ported, validated pure logic (offline, no API keys / DB)."""
from __future__ import annotations

from app.chunking.bundle import build_bundles
from app.chunking.text_chunker import ntok, text_chunks, window
from app.core.models import AuthoredLesson, Chunk, DocRef, ParsedDoc, Section, strict_schema
from app.parsing.stages import stage_of
from app.retrieval.hybrid_search import BM25, rrf_fuse


def _docref(kind="teacher_plan", audience="teacher") -> DocRef:
    return DocRef(
        document_id="d1", bundle_id="g.p.rumbleshaker", doc_id=f"g.p.rumbleshaker:{kind}",
        doc_kind=kind, audience=audience, lesson_folder="RumbleShaker", grade_band="g", program="p",
        source_uri="/x/RumbleShaker/f.pdf", source_filename="f.pdf", file_checksum="abc",
    )


# ---- stage tagging ----
def test_stage_of_maps_lesson_beats():
    assert stage_of("Step 01: Listen") == "listen"
    assert stage_of("Step 03: Make") == "make"
    assert stage_of("Example Rumble Shaker") == "make"
    assert stage_of("Share & Reflect (5 MINUTES)") == "reflect"
    assert stage_of("Standards Alignment") == "standards"
    assert stage_of("Ss") == "other"  # junk header never masquerades as a canonical stage


# ---- token windowing + chunking ----
def test_window_overlap_and_tokens():
    body = " ".join(f"w{i}" for i in range(50))
    wins = window(body, max_t=20, ov_t=5)
    assert len(wins) >= 3
    assert wins[0][1] == ""  # first window has no carryover
    assert wins[1][1] != ""  # later windows carry overlap for continuity


def test_text_chunks_header_anchored_and_tagged():
    parsed = ParsedDoc(parser="pymupdf", sections=[Section(header="Step 02: Explore", page_no=1, text="x" * 200)], visuals=[])
    chunks = text_chunks(_docref(), parsed, max_tokens=64, overlap_tokens=12, min_chars=24)
    assert chunks and all(c.stage == "explore" for c in chunks)
    assert chunks[0].text.startswith("[Step 02: Explore]")  # header travels into the chunk
    assert chunks[0].n_tokens == ntok(chunks[0].text)


# ---- bundle cross-links (teacher <-> activity) ----
def test_cross_links_pair_shared_stages():
    def chunk(kind, stage):
        return Chunk(
            chunk_id=f"g.p.rumbleshaker:{kind}#{stage}.00.00", bundle_id="g.p.rumbleshaker",
            doc_id=f"g.p.rumbleshaker:{kind}", doc_kind=kind, audience="teacher" if kind == "teacher_plan" else "student",
            modality="text", stage=stage, header=stage, page_no=1, page_id="p", text="t", source_path="/f.pdf", content_sha="s",
        )
    chunks = [chunk("teacher_plan", "explore"), chunk("activity_guide", "explore"),
              chunk("teacher_plan", "standards")]
    bundles = build_bundles([_docref("teacher_plan"), _docref("activity_guide", "student")], chunks)
    stages = {cl.stage for cl in bundles["g.p.rumbleshaker"].cross_links}
    assert stages == {"explore"}  # 'standards' is teacher-only -> no link


# ---- hybrid fusion ----
def test_bm25_and_rrf():
    bm = BM25(["the rain falls softly", "build a drum with a handle", "explore the parts"])
    scores = bm.scores("rain soft")
    assert scores[0] > scores[1]
    fused = rrf_fuse(scores, scores, k=60)
    assert len(fused) == 3


# ---- structured-output schema ----
def test_strict_schema_is_openai_compatible():
    sch = strict_schema(AuthoredLesson)
    assert sch["additionalProperties"] is False
    assert set(sch["required"]) == set(sch["properties"].keys())
