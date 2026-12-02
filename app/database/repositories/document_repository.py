"""Document persistence (idempotent by document_id). Spec §5/§8.

Large PDFs stay in GCS — only the reference + lineage metadata is stored here.
"""
from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.models import DocRef
from app.database.models import Document


def upsert_documents(session: Session, docrefs: Sequence[DocRef]) -> int:
    """Insert or update one row per DocRef. Returns the number written."""
    written = 0
    for d in docrefs:
        row = session.get(Document, d.document_id) or Document(document_id=d.document_id)
        row.bundle_id = d.bundle_id
        row.doc_id = d.doc_id
        row.doc_kind = d.doc_kind
        row.audience = d.audience
        row.source_uri = d.source_uri
        row.source_filename = d.source_filename
        row.file_checksum = d.file_checksum
        row.file_size = d.file_size
        row.mime_type = d.mime_type
        row.document_version = d.document_version
        row.processing_status = "indexed"
        row.parser_version = d.parser_version
        row.pipeline_version = d.pipeline_version
        session.add(row)
        written += 1
    return written
