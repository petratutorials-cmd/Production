"""Grounded lesson generation with section-bound text + images. Ported from notebook §⑨/⑨b.

The LLM writes prose only; the pipeline grounds every (doc_kind, stage), attaches the source chunk and
the section's image, and (when the instrument has no corpus match) draws a fresh diagram. So output is
section-based, traceable, and figures can't be hallucinated or misplaced. Offline -> template bodies.
"""
from __future__ import annotations

from pathlib import Path

from app.core.config import Settings
from app.core.models import Chunk, GenDoc, GeneratedLesson, GenSection, LessonRequest, RetrievalQuery
from app.generation.illustration import propose_instrument, render_instrument_diagram
from app.ingestion.lineage import slug
from app.retrieval.expansion import Retriever

SPINE = ["vocabulary", "prep", "overview", "listen", "explore", "make", "reflect", "standards"]
VISUAL_BEATS = {"explore", "make"}


def _ground_stage(retriever: Retriever, story: str, stage: str, kind: str) -> Chunk | None:
    hits = retriever.search(RetrievalQuery(text=f"{story} {stage}", k=8, stage=stage))
    h = next((x for x in hits if x.doc_kind == kind), None) or (hits[0] if hits else None)
    return retriever.chunk_by_id.get(h.chunk_id) if h else None


def _section_image(retriever: Retriever, ref: Chunk | None):
    if ref:
        for x in retriever.chunks:
            if x.page_id == ref.page_id and x.modality in ("picture", "page_image"):
                return x.chunk_id, x.image_path
    return None, None


def generate_lesson(req: LessonRequest, retriever: Retriever, settings: Settings, out_dir: str | Path) -> GeneratedLesson:
    # 1) GROUND every (kind, stage): text chunk + the image bound to that section
    plan: dict = {}
    for kind, _aud in [("teacher_plan", "teacher"), ("activity_guide", "student")]:
        for st in SPINE:
            ref = _ground_stage(retriever, req.story_prompt, st, kind)
            iref, ipath = _section_image(retriever, ref)
            plan[(kind, st)] = {
                "grounded_from": ref.chunk_id if ref else None,
                "image_ref": iref,
                "image_path": ipath,
                "evidence": ref.text[:140] if ref else "",
            }

    # 2) AUTHOR prose only (LLM never invents refs or images)
    if settings.openai_live:
        from app.generation.llm_service import author_lesson

        ctx = "\n".join(
            f"[{k}/{s}] {p['evidence']} (src={p['grounded_from']})" for (k, s), p in plan.items() if p["grounded_from"]
        )
        authored = author_lesson(req.story_prompt, list(plan.keys()), ctx, settings)
        title = authored.lesson_title
        bodies = {(a.doc_kind, a.stage): (a.title, a.body) for a in authored.sections}
    else:
        title = req.new_slug.replace("-", " ").title()
        bodies = {
            (k, s): (s.title(), f"[grounded on {plan[(k, s)]['grounded_from']}] adapt for the new story")
            for (k, s) in plan
        }

    # 3) ASSEMBLE: section-bound text + its image, traceable
    docs = []
    for kind, aud in [("teacher_plan", "teacher"), ("activity_guide", "student")]:
        secs = []
        for st in SPINE:
            ttl, body = bodies.get((kind, st), (st.title(), "[insufficient evidence]"))
            p = plan[(kind, st)]
            secs.append(
                GenSection(
                    stage=st, title=ttl, body=body,
                    grounded_from=p["grounded_from"], image_ref=p["image_ref"], image_path=p["image_path"],
                )
            )
        docs.append(GenDoc(doc_kind=kind, audience=aud, sections=secs))
    lesson = GeneratedLesson(lesson_title=title, story_prompt=req.story_prompt, documents=docs)

    # 4) FRESH DIAGRAM when the new instrument has no corpus match (notebook §⑨b)
    spec = propose_instrument(req.story_prompt, settings)
    islug = slug(spec.instrument_name)
    existing = {slug(b) for b in {c.bundle_id.split(".")[-1] for c in retriever.chunks}}
    if not any(islug in e or e in islug for e in existing):
        dpath = str(Path(out_dir) / "generated" / f"{req.new_slug}-{islug}.png")
        render_instrument_diagram(spec, dpath)
        for d in lesson.documents:
            for s in d.sections:
                if s.stage in VISUAL_BEATS:
                    s.image_ref, s.image_path = f"generated:{islug}", dpath

    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / f"{slug(settings.grade_band)}.{settings.program}.{req.new_slug}.draft.json").write_text(
        lesson.model_dump_json(indent=2)
    )
    return lesson
