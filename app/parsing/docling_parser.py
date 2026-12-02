"""Docling primary parser. Ported verbatim from notebook §④.

Layout model -> semantic sections, structured tables, isolated PICTURE crops. Falls back to
page-images for the visual signal when no PICTURE regions are detected (vector line-art).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from app.core.models import ParsedDoc, Section, Visual
from app.parsing.pymupdf_parser import render_page_images
from app.parsing.stages import is_heading_text, stage_of

_FLOW = {"listen", "explore", "make", "reflect"}


def _fig_score(section_header: str | None) -> int:
    st = stage_of(section_header or "")
    return 2 if st in _FLOW else (1 if st != "other" else 0)


def parse_with_docling(local_path: str, raster_dir: Path, dpi: int = 150) -> ParsedDoc:
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling_core.types.doc import DocItemLabel
    from docling_core.types.doc.document import PictureItem, TableItem, TextItem

    opts = PdfPipelineOptions()
    opts.do_ocr = False
    opts.do_table_structure = True
    opts.table_structure_options.do_cell_matching = True
    opts.generate_picture_images = True
    opts.images_scale = 2.0
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    dl = conv.convert(local_path).document

    raster_dir.mkdir(parents=True, exist_ok=True)
    sections: list[dict] = []
    cur = {"header": "(intro)", "page_no": 1, "lines": []}
    bind_header: str | None = None  # last REAL step/section heading (not the repeated page title)
    pending: list[tuple[int, str, str | None, str, object]] = []  # (page, region, section, hash, pil)
    for item, _level in dl.iterate_items():
        page_no = item.prov[0].page_no if getattr(item, "prov", None) else cur["page_no"]
        if isinstance(item, TextItem):
            text = (item.text or "").strip()
            if not text:
                continue
            is_sec = item.label == DocItemLabel.SECTION_HEADER or is_heading_text(text)
            if is_sec or item.label == DocItemLabel.TITLE:
                if cur["lines"]:
                    sections.append(cur)
                cur = {"header": text, "page_no": page_no, "lines": []}
                if is_sec:
                    bind_header = text  # bind figures only to real step/section headers
            else:
                cur["lines"].append(text)
        elif isinstance(item, TableItem):
            try:
                md_tbl = item.export_to_markdown(dl)
            except TypeError:
                md_tbl = item.export_to_markdown()
            cur["lines"].append("[TABLE]\n" + md_tbl)
        elif isinstance(item, PictureItem):
            pil = item.get_image(dl)
            if pil is None:
                continue
            w, h = pil.size
            aspect = w / max(1, h)
            if aspect >= 2.6 or aspect <= 0.4:  # wide banner / tall strip = page chrome
                region = "header"
            elif max(w, h) < 110:  # tiny icon / glyph
                region = "decoration"
            else:
                region = "body"
            section = bind_header if region == "body" else None
            try:
                ihash = hashlib.md5(pil.tobytes()).hexdigest()[:16]
            except Exception:  # noqa: BLE001
                ihash = f"p{page_no}_{len(pending)}"
            pending.append((page_no, region, section, ihash, pil))
    if cur["lines"]:
        sections.append(cur)

    secs = [
        Section(header=s["header"], page_no=s["page_no"], text=" ".join(s["lines"]).strip())
        for s in sections
        if " ".join(s["lines"]).strip()
    ]

    # Keep only real figures; collapse duplicates; prefer the instance bound to a lesson-flow step.
    kept: dict[str, dict] = {}
    for (pno, region, section, ihash, pil) in pending:
        if region != "body":  # drop banner / footer / tiny icons
            continue
        score = _fig_score(section)
        if ihash not in kept or score > kept[ihash]["score"]:
            kept[ihash] = {"pno": pno, "section": section, "pil": pil, "score": score}
    pics: list[Visual] = []
    for i, info in enumerate(kept.values()):
        path = raster_dir / f"pic{i:02d}_p{info['pno']:02d}.png"
        info["pil"].save(path)
        pics.append(Visual(kind="picture", page_no=info["pno"], image_path=str(path), parser="docling",
                           region="body", section_header=info["section"]))
    visuals = pics if pics else render_page_images(local_path, raster_dir, dpi)
    return ParsedDoc(parser="docling", body_pt=0.0, sections=secs, visuals=visuals)
