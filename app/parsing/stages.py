"""Stage tagging — header -> canonical lesson beat. Ported verbatim from notebook §④.

Stage tagging is structure, so it lives with parsing. Unknown headers -> 'other' (never a spurious
canonical stage), so Listen/Explore/Make/Reflect pair cleanly and junk headers can't masquerade.
"""
from __future__ import annotations

import re

STAGES = [
    ("vocabulary", r"vocabular|key word"),
    ("prep", r"pre-lesson|preparation"),
    ("details", r"activity details|materials"),
    ("overview", r"anticipatory|overview"),
    ("listen", r"\blisten\b|step 0?1|read"),
    ("explore", r"\bexplore\b|step 0?2|parts"),
    ("make", r"\bmake\b|step 0?3|build|invent|example"),   # 'example build' is part of Make
    ("reflect", r"share|reflect|closure"),
    ("connection", r"real-world|real world"),
    ("standards", r"standard"),
    ("instruction", r"instruction"),
]

SUBHEAD = re.compile(r"^\s*step\s*0?\d\b", re.IGNORECASE)   # HEADER FIX: promote 'Step 0N' sub-headings


def is_heading_text(text: str) -> bool:
    return bool(SUBHEAD.match(text))


def stage_of(header: str) -> str:
    hl = (header or "").lower()
    for name, pattern in STAGES:
        if re.search(pattern, hl):
            return name
    return "other"
