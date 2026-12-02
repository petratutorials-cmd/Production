"""Fresh-diagram rendering produces a real PNG (offline)."""
from __future__ import annotations

from pathlib import Path

from app.core.models import InstrumentSpec, PartSpec
from app.generation.illustration import render_instrument_diagram


def test_render_instrument_diagram(tmp_path):
    spec = InstrumentSpec(
        instrument_name="Thunder Rumbler",
        parts=[PartSpec(name="Drum Head", description="tap"), PartSpec(name="Handle", description="hold")],
    )
    out = tmp_path / "diagram.png"
    path = render_instrument_diagram(spec, str(out))
    assert Path(path).exists() and Path(path).stat().st_size > 1000
