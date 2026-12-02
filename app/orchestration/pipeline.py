"""End-to-end orchestration: ingest -> parse -> caption -> chunk -> bundle -> embed -> retrieve/generate.

Single-node, in-memory index (backs the API and tests). The production swap is persistence: parsed
artifacts to GCS, chunks+vectors to pgvector (app/database), while these interfaces stay identical.
"""
from __future__ import annotations

from pathlib import Path

from app.chunking.bundle import build_bundles
from app.chunking.bundle import write_local as write_bundle
from app.chunking.multimodal_chunker import chunk_document
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.models import (
    BundleManifest,
    Chunk,
    GeneratedLesson,
    LessonRequest,
    RetrievalQuery,
    RetrievalResult,
)
from app.embeddings.embedding_service import VectorStore
from app.generation.response_generator import generate_lesson
from app.ingestion.document_ingestion import discover_corpus
from app.parsing.image_extractor import caption_image
from app.parsing.pdf_parser import parse
from app.retrieval.expansion import Retriever

log = get_logger("pipeline")


class RagPipeline:
    def __init__(self, settings: Settings | None = None, index_dir: str = "_index"):
        self.settings = settings or get_settings()
        self.index_dir = Path(index_dir)
        self.chunks: list[Chunk] = []
        self.bundles: dict[str, BundleManifest] = {}
        self.retriever: Retriever | None = None
        self.docrefs: list = []          # retained for DB persistence (kb_builder)
        self.store: VectorStore | None = None

    def build_index(self, corpus_root: str) -> RagPipeline:
        docrefs = discover_corpus(corpus_root, self.settings, cache_dir=self.index_dir / "_gcs")
        chunks: list[Chunk] = []
        for d in docrefs:
            raster_dir = self.index_dir / "rasters" / d.doc_id.replace(":", "__")
            parsed = parse(d.source_uri, raster_dir)
            captions = {
                v.image_path: caption_image(
                    v.image_path,
                    f"{d.doc_kind} — " + next((s.header for s in parsed.sections if s.page_no == v.page_no), ""),
                )
                for v in parsed.visuals
            }
            chunks += chunk_document(
                d, parsed, captions, self.settings.max_tokens, self.settings.overlap_tokens, self.settings.min_chars
            )
            log.info("indexed %s (%d visuals)", d.doc_id, len(parsed.visuals))
        self.chunks = chunks
        self.docrefs = docrefs
        self.bundles = build_bundles(docrefs, chunks)
        for b in self.bundles.values():
            write_bundle(b, self.index_dir)
        store = VectorStore(chunks, self.settings)
        self.store = store
        self.retriever = Retriever(chunks, store, self.bundles, self.settings)
        log.info("index built: %d chunks, %d bundles, mode=%s", len(chunks), len(self.bundles), store.mode)
        return self

    def query(self, q: RetrievalQuery) -> RetrievalResult:
        assert self.retriever, "call build_index() first"
        return self.retriever.retrieve(q)

    def generate(self, req: LessonRequest) -> GeneratedLesson:
        assert self.retriever, "call build_index() first"
        return generate_lesson(req, self.retriever, self.settings, self.index_dir)
