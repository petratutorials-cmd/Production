"""Document management endpoints. Spec §10."""
from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api.dependencies import get_pipeline, rebuild_pipeline
from app.api.schemas.api_models import IngestRequest, IngestResponse
from app.core.config import get_settings
from app.core.logging import get_logger
from app.ingestion.gcs_client import StorageClient

router = APIRouter(prefix="/documents", tags=["documents"])
log = get_logger("documents")


@router.post("/ingest", response_model=IngestResponse)
def ingest(body: IngestRequest):
    try:
        p = rebuild_pipeline(body.corpus_root)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"ingestion failed: {exc}") from exc
    return IngestResponse(chunks=len(p.chunks), bundles=len(p.bundles), mode=p.retriever.store.mode)


@router.post("/ingest-pdf", status_code=202)
async def ingest_pdf(file: UploadFile = File(...), lesson: str = Form(...)):  # noqa: B008 — FastAPI deps
    """Upload a NEW lesson PDF: lands it in the GCS pdfs bucket under Lessons/<lesson>/ for the
    ingestion worker to index (idempotent by checksum). Returns the object URI."""
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="only .pdf files are accepted")
    settings = get_settings()
    data = await file.read()
    tmp_path = None
    uri = f"gs://{settings.gcs_bucket_pdfs}/Lessons/{lesson}/{file.filename}"
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        StorageClient().upload(tmp_path, uri)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"upload failed: {exc}") from exc
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)
    log.info("ingest-pdf accepted: %s (%d bytes) -> %s", file.filename, len(data), uri)
    return {"status": "accepted", "uri": uri, "lesson": lesson, "bytes": len(data),
            "note": "queued for indexing by the ingestion worker (idempotent by checksum)"}


@router.get("")
def list_documents():
    p = get_pipeline()
    return {
        "bundles": [
            {"bundle_id": b.bundle_id, "lesson": b.lesson_folder, "documents": b.documents}
            for b in p.bundles.values()
        ]
    }


@router.get("/{bundle_id}")
def get_bundle(bundle_id: str):
    p = get_pipeline()
    b = p.bundles.get(bundle_id)
    if not b:
        raise HTTPException(status_code=404, detail="bundle not found")
    return b.model_dump()


@router.get("/{bundle_id}/status")
def bundle_status(bundle_id: str):
    p = get_pipeline()
    b = p.bundles.get(bundle_id)
    if not b:
        raise HTTPException(status_code=404, detail="bundle not found")
    return {"bundle_id": bundle_id, "indexed": True, "chunks": len(b.chunks), "cross_links": len(b.cross_links)}
