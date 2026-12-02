"""Idempotent, lineage-aware ingestion. Ported from notebook §③ + spec §5.

Produces a DocRef for each PDF with a content checksum and stable document_id. Checksum-based
idempotency means an unchanged PDF is not reprocessed. `discover_folder` walks a Lessons/<lesson>/
tree (local or simulated GCS) exactly like the notebook.
"""
from __future__ import annotations

import os
from pathlib import Path

from app.core.config import Settings
from app.core.models import DocRef
from app.ingestion.gcs_client import StorageClient
from app.ingestion.lineage import classify, document_id, sha256_hex, slug, utcnow_iso


def make_docref(
    source_uri: str,
    filename: str,
    lesson_folder: str,
    data: bytes,
    settings: Settings,
) -> DocRef:
    bundle_id = f"{slug(settings.grade_band)}.{settings.program}.{slug(lesson_folder)}"
    doc_kind, audience = classify(filename)
    checksum = sha256_hex(data)
    return DocRef(
        document_id=document_id(checksum, bundle_id, doc_kind),
        bundle_id=bundle_id,
        doc_id=f"{bundle_id}:{doc_kind}",
        doc_kind=doc_kind,
        audience=audience,
        lesson_folder=lesson_folder,
        grade_band=settings.grade_band,
        program=settings.program,
        source_uri=source_uri,
        source_filename=filename,
        file_checksum=checksum,
        file_size=len(data),
        parser_version=settings.parser_version,
        pipeline_version=settings.pipeline_version,
        ingestion_timestamp=utcnow_iso(),
    )


def discover_folder(root: str, settings: Settings) -> list[DocRef]:
    """Walk Lessons/<lesson>/*.pdf (local path) -> DocRefs. GCS variant lists blobs the same way."""
    out: list[DocRef] = []
    lessons = Path(root) / "Lessons"
    for lesson_dir in sorted(p for p in lessons.iterdir() if p.is_dir()):
        for pdf in sorted(lesson_dir.glob("*.pdf")):
            data = pdf.read_bytes()
            out.append(make_docref(str(pdf), pdf.name, lesson_dir.name, data, settings))
    return out


def discover_corpus(root: str, settings: Settings, cache_dir: str | Path = "./_gcs_cache") -> list[DocRef]:
    """Discover a corpus whether it is a local folder or a `gs://` bucket root.

    - local path            -> walk it directly.
    - gs://… + USE_GCS=1     -> mirror Lessons/**/*.pdf locally, then walk the mirror (one download each).
    - gs://… without USE_GCS -> walk the simulated local mirror under CHATTERBOX_LOCAL_STORAGE.
    Parsing always runs on local files, so the rest of the pipeline is unchanged.
    """
    if not root.startswith("gs://"):
        return discover_folder(root, settings)
    storage = StorageClient()
    if os.getenv("CHATTERBOX_USE_GCS") == "1":
        dest = Path(cache_dir)
        storage.mirror_lessons(root, dest)
        return discover_folder(str(dest), settings)
    return discover_folder(str(storage._local(root)), settings)  # dev simulation (local mirror)


def is_duplicate(dref: DocRef, known_checksums: set[str] | None) -> bool:
    """Checksum-based idempotency: skip unchanged documents (spec §5)."""
    return bool(known_checksums) and dref.file_checksum in known_checksums
