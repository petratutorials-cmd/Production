"""Parser dispatcher — Docling primary, PyMuPDF last-resort (loud). Notebook §④ `parse_document`.

Contract: parse(local_path, raster_dir) -> ParsedDoc. Any parser is swappable behind this.
"""
from __future__ import annotations

from pathlib import Path

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.models import ParsedDoc
from app.parsing.pymupdf_parser import parse_with_pymupdf

log = get_logger("parsing")


def parse(local_path: str, raster_dir: str | Path) -> ParsedDoc:
    cfg = get_settings()
    rdir = Path(raster_dir)
    try:
        import docling  # noqa: F401

        from app.parsing.docling_parser import parse_with_docling

        return parse_with_docling(local_path, rdir, cfg.raster_dpi)
    except Exception as exc:
        if cfg.require_docling:
            raise RuntimeError(f"Docling is the required primary parser but is unavailable: {exc}") from exc
        log.warning(
            "DOCLING UNAVAILABLE (%s) — last-resort PyMuPDF structural parse for %s",
            type(exc).__name__,
            Path(local_path).name,
        )
        return parse_with_pymupdf(local_path, rdir, cfg.raster_dpi)
