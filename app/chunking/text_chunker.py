"""Token-aware, header-anchored, overlapped text chunking. Ported verbatim from notebook §⑥.

Chunks are sized by TOKENS (the embedding/LLM unit) with token OVERLAP so meaning that straddles a
boundary survives in both neighbours — continuity for retrieval and the LLM. The header travels into
every window. tiktoken when available; word-estimate fallback otherwise.
"""
from __future__ import annotations

import hashlib

from app.core.models import Chunk, DocRef, ParsedDoc
from app.parsing.stages import stage_of

try:  # exact tokens
    import tiktoken

    _ENC = tiktoken.get_encoding("cl100k_base")
    TOKENIZER = "tiktoken/cl100k_base"
except Exception:  # noqa: BLE001  (offline / not installed)
    _ENC = None
    TOKENIZER = "word-estimate"


def enc(s: str):
    return _ENC.encode(s) if _ENC else s.split()


def dec(tokens) -> str:
    return _ENC.decode(tokens) if _ENC else " ".join(tokens)


def ntok(s: str) -> int:
    return len(enc(s))


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def window(body: str, max_t: int, ov_t: int) -> list[tuple[str, str]]:
    """Legacy within-section windower (kept for compatibility). text_chunks now carries overlap
    across section boundaries via `windows` + a running tail (see below)."""
    toks = enc(body)
    if len(toks) <= max_t:
        return [(body, "")]
    out: list[tuple[str, str]] = []
    start = 0
    while start < len(toks):
        end = min(len(toks), start + max_t)
        over = "" if start == 0 else dec(toks[max(0, start - ov_t):start])
        out.append((dec(toks[start:end]), over))
        if end == len(toks):
            break
        start = end
    return out


def windows(body: str, max_t: int) -> list[str]:
    """Split a section body into token windows of up to max_t (overlap added by the caller)."""
    toks = enc(body)
    if len(toks) <= max_t:
        return [body]
    out: list[str] = []
    start = 0
    while start < len(toks):
        end = min(len(toks), start + max_t)
        out.append(dec(toks[start:end]))
        if end == len(toks):
            break
        start = end
    return out


def text_chunks(dref: DocRef, parsed: ParsedDoc, max_tokens: int, overlap_tokens: int, min_chars: int) -> list[Chunk]:
    """Header-anchored chunks with GUARANTEED per-chunk overlap: every chunk (except the first of the
    document) carries the tail of the previous chunk — within AND across section boundaries."""
    chunks: list[Chunk] = []
    prev_tail = ""  # running overlap carried forward; resets per document (this call)
    for si, sec in enumerate(parsed.sections):
        if len(sec.text) < min_chars:
            continue
        stage = stage_of(sec.header)
        page_id = f"{dref.doc_id}@p{sec.page_no}"
        prefix = f"[{sec.header}] "
        budget = max(32, max_tokens - ntok(prefix) - overlap_tokens)
        modality = "table" if sec.text.startswith("[TABLE]") else "text"
        for pi, win in enumerate(windows(sec.text, budget)):
            over = prev_tail
            txt = prefix + ((over + " … ") if over else "") + win
            chunks.append(
                Chunk(
                    chunk_id=f"{dref.doc_id}#{stage}.{si:02d}.{pi:02d}",
                    bundle_id=dref.bundle_id,
                    doc_id=dref.doc_id,
                    document_id=dref.document_id,
                    doc_kind=dref.doc_kind,
                    audience=dref.audience,
                    modality=modality,
                    stage=stage,
                    header=sec.header,
                    page_no=sec.page_no,
                    page_id=page_id,
                    text=txt,
                    n_tokens=ntok(txt),
                    source_path=dref.source_uri,
                    content_sha=_sha(txt.encode()),
                )
            )
            wt = enc(win)  # next chunk overlaps THIS body's tail
            prev_tail = dec(wt[-overlap_tokens:]) if (overlap_tokens and wt) else ""
    return chunks
