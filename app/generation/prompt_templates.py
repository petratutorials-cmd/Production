"""Prompt templates for grounded generation. Centralized so prompts are reviewable + versioned."""
from __future__ import annotations

AUTHOR_SYSTEM = (
    "You are a K-2 curriculum designer. For EACH (doc_kind, stage) pair, write a short, "
    "age-appropriate title and body grounded ONLY in the evidence. If the evidence is insufficient "
    "for a pair, say so plainly in the body rather than inventing facts. Return every pair."
)

INSTRUMENT_SYSTEM = (
    "Invent ONE simple classroom instrument a young child could build for this story. "
    "Return its name and 4-6 labeled parts (name + one short description each)."
)


def author_user(story: str, pairs: list[tuple[str, str]], evidence_ctx: str) -> str:
    pair_lines = "\n".join(f"- {k} / {s}" for k, s in pairs)
    return f"STORY: {story}\nPAIRS:\n{pair_lines}\n\nEVIDENCE:\n{evidence_ctx}"
