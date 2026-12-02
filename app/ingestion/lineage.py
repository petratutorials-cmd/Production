"""Lineage + identity. Ported from notebook §③ (discover_documents / classify) + spec §5.

Path-derived, hierarchical IDs are the backbone of traceability:
  bundle_id = grade.program.lesson ; doc_id = bundle:doc_kind ; document_id = sha-stable.
"""
from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime

DOC_KINDS = {
    "teacher": ("teacher_plan", "teacher"),
    "activity": ("activity_guide", "student"),
    "family": ("family_sheet", "family"),
}


def slug(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", (s or "").lower()).strip()
    return re.sub(r"[\s_-]+", "-", s)


def sha256_hex(data: bytes, n: int = 16) -> str:
    return hashlib.sha256(data).hexdigest()[:n]


def classify(filename: str) -> tuple[str, str]:
    low = filename.lower()
    for key, val in DOC_KINDS.items():
        if key in low:
            return val
    return ("document", "teacher")


def utcnow_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def document_id(file_checksum: str, bundle_id: str, doc_kind: str) -> str:
    """Stable, globally-unique id derived from content + logical identity (spec §5)."""
    return sha256_hex(f"{bundle_id}:{doc_kind}:{file_checksum}".encode(), 24)
