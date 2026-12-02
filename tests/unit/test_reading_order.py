"""Reading-order (band->column) unit test with a synthetic page (no PDF needed).

Realistic fixture: a 'card' is a cluster of closely-spaced lines (gaps < band). Two side-by-side
cards share a band and are separated by a column gap; stacked sections are separated by a band gap.
"""
from __future__ import annotations

from app.parsing.reading_order import reading_order


class _FakePage:
    def __init__(self, lines):  # lines: list of (x0, y0, text)
        self._blocks = [
            {"lines": [{"bbox": (x0, y0, x0 + 50, y0 + 9), "spans": [{"text": t, "size": 10, "color": 0}]}]}
            for (x0, y0, t) in lines
        ]

    def get_text(self, _mode):
        return {"blocks": self._blocks}


def test_side_by_side_cards_read_left_then_right():
    # Left card (x=50) and right card (x=400) occupy the same vertical band (tight line spacing).
    page = _FakePage(
        [(50, 100, "A1"), (400, 101, "B1"), (50, 110, "A2"), (400, 111, "B2"), (50, 120, "A3")]
    )
    order = [row[4] for row in reading_order(page)]
    assert order == ["A1", "A2", "A3", "B1", "B2"]  # left column fully, then right column


def test_stacked_sections_read_top_to_bottom():
    # Two sections separated by a clear vertical gap (> band).
    page = _FakePage([(50, 300, "bottom1"), (50, 308, "bottom2"), (50, 100, "top1"), (50, 108, "top2")])
    order = [row[4] for row in reading_order(page)]
    assert order == ["top1", "top2", "bottom1", "bottom2"]
