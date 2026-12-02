"""Fresh section diagram when the corpus has no match. Ported from notebook §⑨b.

The LLM proposes a spec (no pixels); we render a clean, brand-coloured labeled diagram deterministically
with matplotlib, so figures can't be hallucinated. Offline -> a demo spec.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from app.core.config import Settings
from app.core.models import InstrumentSpec, PartSpec

PAL = {"plum": "#5B2A86", "coral": "#FF6F61", "gold": "#F4A31C", "teal": "#17A398", "ink": "#2C2340", "mist": "#F3ECFA"}


def propose_instrument(story: str, settings: Settings) -> InstrumentSpec:
    if settings.openai_live:
        from app.generation.llm_service import propose_instrument as llm_propose

        return llm_propose(story, settings)
    return InstrumentSpec(
        instrument_name="Thunder Rumbler",
        parts=[
            PartSpec(name="Drum Head", description="Tap the top to make a thunder beat"),
            PartSpec(name="Rumble Chamber", description="Beads that rumble when shaken"),
            PartSpec(name="Resonator Body", description="Hollow middle makes it louder"),
            PartSpec(name="Storm Beads", description="Patter softly like falling rain"),
            PartSpec(name="Grip Handle", description="Hold here while you play"),
        ],
    )


def render_instrument_diagram(spec: InstrumentSpec, out_path: str) -> str:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Ellipse, FancyBboxPatch

    parts = spec.parts
    fig, ax = plt.subplots(figsize=(7.6, 4.3))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.text(0.2, 5.65, spec.instrument_name, fontsize=17, fontweight="bold", color=PAL["plum"])
    ax.add_patch(FancyBboxPatch((1.1, 1.1), 2.7, 2.7, boxstyle="round,pad=0.08", lw=3, edgecolor=PAL["ink"], facecolor=PAL["mist"]))
    ax.add_patch(Ellipse((2.45, 3.85), 2.7, 0.8, lw=3, edgecolor=PAL["ink"], facecolor=PAL["gold"]))
    ax.add_patch(FancyBboxPatch((2.15, 0.2), 0.6, 1.0, boxstyle="round,pad=0.05", lw=3, edgecolor=PAL["ink"], facecolor=PAL["coral"]))
    cols = [PAL["gold"], PAL["teal"], PAL["coral"], PAL["plum"], PAL["teal"], PAL["coral"]]
    ys = np.linspace(4.7, 0.7, len(parts))
    for i, (p, y) in enumerate(zip(parts, ys), 1):
        ax.add_patch(Circle((5.5, y), 0.24, color=cols[(i - 1) % len(cols)]))
        ax.text(5.5, y, str(i), ha="center", va="center", color="white", fontsize=11, fontweight="bold")
        ax.text(5.95, y + 0.04, p.name, fontsize=11.5, fontweight="bold", color=PAL["ink"], va="center")
        ax.text(5.95, y - 0.26, p.description[:44], fontsize=8.2, color="#5a5168", va="center")
    plt.tight_layout()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path
