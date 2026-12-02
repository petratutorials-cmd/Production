"""Multimodal chunking — image/visual chunks + the full chunk_document. Notebook §⑥.

Each visual becomes a chunk whose embeddable text is its vision caption (caption-then-embed bridge),
so a text query can reach it and it can be placed per section via page_id.
"""
from __future__ import annotations

from app.chunking.text_chunker import _sha, ntok, text_chunks
from app.core.models import Chunk, DocRef, ImageCaption, ParsedDoc
from app.parsing.stages import stage_of


def visual_chunks(dref: DocRef, parsed: ParsedDoc, captions: dict[str, ImageCaption]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for vi, v in enumerate(parsed.visuals):
        if v.region in ("header", "footer"):  # banner / footer decorations are not content
            continue
        cap = captions.get(v.image_path)
        cap_text = (
            f"{cap.image_type}: {cap.content}. Purpose: {cap.educational_purpose}. Labels: {cap.ocr_text}"
            if cap
            else "(image)"
        )
        modality = "picture" if v.kind == "picture" else "page_image"
        vstage = stage_of(v.section_header) if v.section_header else "visual"  # step the figure reads under
        chunks.append(
            Chunk(
                chunk_id=f"{dref.doc_id}#image.{vi:02d}.p{v.page_no:02d}",
                bundle_id=dref.bundle_id,
                doc_id=dref.doc_id,
                document_id=dref.document_id,
                doc_kind=dref.doc_kind,
                audience=dref.audience,
                modality=modality,
                stage=vstage,
                header=(v.section_header or f"(image p{v.page_no})"),
                page_no=v.page_no,
                page_id=f"{dref.doc_id}@p{v.page_no}",
                text=cap_text,
                n_tokens=ntok(cap_text),
                image_path=v.image_path,
                source_path=dref.source_uri,
                content_sha=_sha(cap_text.encode()),
            )
        )
    return chunks


def chunk_document(
    dref: DocRef,
    parsed: ParsedDoc,
    captions: dict[str, ImageCaption],
    max_tokens: int,
    overlap_tokens: int,
    min_chars: int,
) -> list[Chunk]:
    return text_chunks(dref, parsed, max_tokens, overlap_tokens, min_chars) + visual_chunks(dref, parsed, captions)
