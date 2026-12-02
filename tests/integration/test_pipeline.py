"""End-to-end pipeline test — builds an in-memory index from a corpus and evaluates it.

Runs only when CHATTERBOX_CORPUS_ROOT points at a Lessons/ tree (otherwise skipped). Offline-safe:
uses the TF-IDF fallback embedder + heuristic parser when no keys/Docling are present.
"""
import os

import pytest

pytestmark = pytest.mark.integration

CORPUS = os.getenv("CHATTERBOX_CORPUS_ROOT")


@pytest.mark.skipif(not CORPUS, reason="set CHATTERBOX_CORPUS_ROOT to a Lessons/ tree")
def test_build_retrieve_generate(tmp_path):
    from app.core.models import LessonRequest, RetrievalQuery
    from app.orchestration.pipeline import RagPipeline
    from tests.evaluation.evaluate import evaluate, load_golden

    pipe = RagPipeline(index_dir=str(tmp_path)).build_index(CORPUS)
    assert pipe.chunks and pipe.retriever

    res = pipe.query(RetrievalQuery(text="how do children make the sound of rain?", k=1))
    assert res.results  # retrieval returns something
    assert any(r.modality in ("page_image", "picture") for r in res.expanded)  # section image came along

    lesson = pipe.generate(LessonRequest(story_prompt="A shy cloud learns to rumble like thunder.", new_slug="nimbo"))
    assert all(s.grounded_from for d in lesson.documents for s in d.sections)  # every section grounded

    report = evaluate(pipe, load_golden("tests/evaluation/golden.json"), k=5)
    print("EVAL BASELINE:", report)
    assert report["n"] == 5
