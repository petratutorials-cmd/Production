"""Canonical parsed-artifact JSON: validate + (de)serialize. Spec §6.

Every parsed artifact is a ParsedDoc with a schema_version and a reference to its source document.
Validate before storing; this is the contract between parsing and everything downstream.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.core.models import JSON_SCHEMA_VERSION, ParsedDoc


def to_json(parsed: ParsedDoc, document_id: str, document_version: int) -> str:
    payload = parsed.model_dump()
    payload["document_id"] = document_id
    payload["document_version"] = document_version
    payload["schema_version"] = JSON_SCHEMA_VERSION
    return json.dumps(payload, ensure_ascii=False, indent=2)


def validate(raw: str) -> ParsedDoc:
    """Parse + validate an artifact against the current schema (raises on mismatch)."""
    data = json.loads(raw)
    version = data.get("schema_version")
    if version != JSON_SCHEMA_VERSION:
        raise ValueError(f"artifact schema_version {version!r} != expected {JSON_SCHEMA_VERSION!r}")
    return ParsedDoc.model_validate(data)


def write_local(parsed: ParsedDoc, path: str | Path, document_id: str, document_version: int = 1) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_json(parsed, document_id, document_version))
    return path
