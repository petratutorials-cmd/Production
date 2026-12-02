"""Band->column reading order. Ported verbatim from notebook §④ (the validated fix).

Designed pages mix stacked sections with side-by-side cards; PyMuPDF's native block order interleaves
them (a section's body can land after the next heading). We segment the page into horizontal BANDS
(vertical gaps), split each band into COLUMNS (horizontal gaps), and read each column top->bottom.
Returns [x0, y0, x1, y1, text, span].
"""
from __future__ import annotations

from typing import Any


def reading_order(page: Any, band: int = 14, col: int = 36) -> list[list]:
    lines: list[list] = []
    for block in page.get_text("dict")["blocks"]:
        for ln in block.get("lines", []):
            if not ln["spans"]:
                continue
            text = "".join(s["text"] for s in ln["spans"]).strip()
            if text:
                x0, y0, x1, y1 = ln["bbox"]
                lines.append([x0, y0, x1, y1, text, ln["spans"][0]])
    if not lines:
        return []

    lines.sort(key=lambda r: r[1])
    bands: list[list] = []
    cur = [lines[0]]
    ymax = lines[0][3]
    for ln in lines[1:]:
        if ln[1] - ymax > band:
            bands.append(cur)
            cur = [ln]
        else:
            cur.append(ln)
        ymax = max(ymax, ln[3])
    bands.append(cur)

    out: list[list] = []
    for bnd in bands:
        bnd.sort(key=lambda r: r[0])
        cols: list[list] = []
        cc = [bnd[0]]
        cx = bnd[0][2]
        for ln in bnd[1:]:
            if ln[0] - cx > col:
                cols.append(cc)
                cc = [ln]
            else:
                cc.append(ln)
            cx = max(cx, ln[2])
        cols.append(cc)
        for c in cols:
            c.sort(key=lambda r: r[1])
            out += c
    return out
