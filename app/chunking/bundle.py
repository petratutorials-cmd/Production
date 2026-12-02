"""Bundle manifests + teacher<->activity cross-links. Ported verbatim from notebook §⑥.

A bundle = one lesson folder = teacher plan + activity guide. cross_links pair the two documents at
a shared stage (the lesson spine), which powers cross-link retrieval expansion.
"""
from __future__ import annotations

from pathlib import Path

from app.core.models import BundleManifest, Chunk, CrossLink, DocRef


def build_bundles(docrefs: list[DocRef], chunks: list[Chunk]) -> dict[str, BundleManifest]:
    bundles: dict[str, BundleManifest] = {}
    for d in docrefs:
        dch = [c for c in chunks if c.doc_id == d.doc_id]
        b = bundles.setdefault(
            d.bundle_id,
            BundleManifest(
                bundle_id=d.bundle_id,
                lesson_folder=d.lesson_folder,
                grade_band=d.grade_band,
                program=d.program,
                lineage={"source": d.source_uri, "ingested_at": d.ingestion_timestamp},
                documents=[],
                chunks=[],
                cross_links=[],
            ),
        )
        b.documents.append(
            {
                "doc_id": d.doc_id,
                "document_id": d.document_id,
                "doc_kind": d.doc_kind,
                "audience": d.audience,
                "source_file": d.source_filename,
                "source_sha": d.file_checksum,
                "n_chunks": len(dch),
            }
        )
        b.chunks.extend(dch)

    for b in bundles.values():
        by_stage: dict[str, dict[str, list[str]]] = {}
        for c in b.chunks:
            if c.modality == "text":
                by_stage.setdefault(c.stage, {}).setdefault(c.doc_kind, []).append(c.chunk_id)
        for stage, kinds in by_stage.items():
            t = kinds.get("teacher_plan", [])
            a = kinds.get("activity_guide", [])
            if t and a:
                b.cross_links.append(CrossLink(relation="same_stage", stage=stage, teacher=t[0], activity=a[0]))
    return bundles


def write_local(bundle: BundleManifest, out_dir: str | Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{bundle.bundle_id}.json"
    path.write_text(bundle.model_dump_json(indent=2))
    return path
