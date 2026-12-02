"""PyMuPDF structural parser (last-resort) + page-image renderer. Ported from notebook §④.

Headings by relative font size + 'Step 0N' sub-heading promotion; band->column reading order so each
heading keeps its own body. Page-image is the deliberate visual unit for vector-illustrated pages.
"""
from __future__ import annotations

import statistics
from pathlib import Path

from app.core.models import ParsedDoc, Section, Visual
from app.parsing.reading_order import reading_order
from app.parsing.stages import is_heading_text


def _near_white(rgb) -> bool:
    return rgb is not None and min(rgb) > 0.80


def render_page_images(source_path: str, raster_dir: Path, dpi: int) -> list[Visual]:
    """Deliberate PAGE-IMAGE strategy (ColPali-style): the page is the visual unit for designed
    pages. A render step (not the heuristic parser)."""
    import pymupdf

    raster_dir.mkdir(parents=True, exist_ok=True)
    visuals: list[Visual] = []
    for pno, page in enumerate(pymupdf.open(source_path), 1):
        path = raster_dir / f"page_p{pno:02d}.png"
        page.get_pixmap(dpi=dpi).save(str(path))
        visuals.append(Visual(kind="page", page_no=pno, image_path=str(path), parser="render", region="page"))
    return visuals


def parse_with_pymupdf(local_path: str, raster_dir: Path, dpi: int = 150) -> ParsedDoc:
    import pymupdf

    doc = pymupdf.open(local_path)
    sizes = [
        round(sp["size"], 1)
        for pg in doc
        for b in pg.get_text("dict")["blocks"]
        for ln in b.get("lines", [])
        for sp in ln["spans"]
    ]
    body = statistics.median(sizes) if sizes else 10.0
    hmin = body * 1.35

    secs: list[dict] = []
    cur = {"header": "(intro)", "page_no": 1, "lines": []}
    for pno, page in enumerate(doc, 1):
        for x0, y0, x1, y1, t, sp in reading_order(page):
            rgb = tuple(c / 255 for c in pymupdf.sRGB_to_rgb(sp["color"]))
            if (sp["size"] >= hmin and len(t) < 64 or is_heading_text(t)) and not _near_white(rgb):
                if cur["lines"]:
                    secs.append(cur)
                cur = {"header": t, "page_no": pno, "lines": []}
            elif not _near_white(rgb):
                cur["lines"].append(t)
    if cur["lines"]:
        secs.append(cur)

    sections = [
        Section(header=s["header"], page_no=s["page_no"], text=" ".join(s["lines"]).strip())
        for s in secs
        if " ".join(s["lines"]).strip()
    ]
    return ParsedDoc(
        parser="pymupdf",
        body_pt=round(body, 1),
        sections=sections,
        visuals=render_page_images(doc.name, raster_dir, dpi),
    )
