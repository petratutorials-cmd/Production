# MODULARIZATION_PLAN.md — notebook → production modules

**Phase:** 1 deliverable. Maps **every confirmed working notebook component** to its intended production Python module, with the interface it will expose and the tests that will prove it. No code is written yet (awaiting approval).

Guiding rules: preserve validated logic (rule 3), typed interfaces + clear boundaries (rule 5), no duplicated code (rule 4), a test per module (rule 11), config outside code (rule 6).

---

## 1. Target package layout (adapted from spec §15)

```
Production/
├── app/
│   ├── core/            config.py (Settings), logging.py, security.py, models.py (shared Pydantic contracts)
│   ├── ingestion/       gcs_client.py, document_ingestion.py, lineage.py
│   ├── parsing/         pdf_parser.py, docling_parser.py, pymupdf_parser.py, reading_order.py,
│   │                    stages.py, image_extractor.py (captioner), table_extractor.py, json_schema.py
│   ├── chunking/        text_chunker.py (token windowing), multimodal_chunker.py, bundle.py
│   ├── embeddings/      embedding_service.py, model_registry.py
│   ├── database/        connection.py, repositories/, migrations/
│   ├── retrieval/       vector_search.py, hybrid_search.py (BM25+RRF), reranker.py, expansion.py
│   ├── generation/      llm_service.py, prompt_templates.py, response_generator.py, illustration.py
│   ├── orchestration/   pipeline.py
│   ├── api/             routes/, schemas/, dependencies.py
│   └── main.py
├── frontend/            streamlit_app.py
├── workers/             ingestion_worker.py
├── terraform/           modules/, environments/{dev,staging,prod}/
├── tests/               unit/, integration/, api/, evaluation/
├── scripts/  docs/  .github/workflows/
├── Dockerfile  docker-compose.yml  pyproject.toml  requirements.txt  .env.example  README.md
```

---

## 2. Component → module mapping (authoritative)

| Notebook component | → Production module | Exposed interface (typed) | Tests |
|---|---|---|---|
| `Settings` | `core/config.py` | `Settings(BaseSettings)` from env + Secret Manager | unit: validation, env override |
| All Pydantic contracts (`DocRef, Section, Visual, Chunk, BundleManifest, RetrievalQuery/Hit/Result, Gen*, InstrumentSpec`) | `core/models.py` (+ per-module schemas) | importable models; `json_schema.py` versions the parsed-artifact schema | unit: round-trip, schema-version pin |
| `discover_documents, classify, _slug, _sha` | `ingestion/document_ingestion.py`, `ingestion/lineage.py` | `ingest(uri) -> DocRef`; checksum idempotency, duplicate detection, status | unit + integration (GCS mock) |
| GCS read/write (new) | `ingestion/gcs_client.py` | `get/put/list`, signed URIs | integration (emulator) |
| `parse_document` dispatcher | `parsing/pdf_parser.py` | `parse(DocRef) -> ParsedDoc` (Docling-first, loud fallback, `require_docling`) | unit (dispatch), integration (both parsers) |
| `parse_with_docling` | `parsing/docling_parser.py` | `parse(path) -> ParsedDoc` | integration (real Docling) 🟡 |
| `parse_with_pymupdf`, `reading_order`, `is_heading_text`/`SUBHEAD`, `_page_images` | `parsing/pymupdf_parser.py`, `parsing/reading_order.py` | `parse(path)`, `reading_order(page)` | unit (band→column on fixtures) ✅ |
| `STAGES`, `stage_of` | `parsing/stages.py` | `stage_of(header) -> str` | unit (cross-link stages) ✅ |
| `caption_image`, `ImageCaption` | `parsing/image_extractor.py` | `caption(image, ctx) -> ImageCaption`; OCR | unit (demo), contract (OpenAI) 🟡 |
| Table markdown (Docling) | `parsing/table_extractor.py` | `extract_tables(doc)` | integration 🟡 |
| Canonical JSON + validation | `parsing/json_schema.py` | `validate(artifact)`, versioned schema; write to GCS | unit (schema), integration (GCS) |
| `_window, enc/dec/ntok, chunk_document` | `chunking/text_chunker.py` | `chunk(ParsedDoc, cfg) -> list[Chunk]` (token window + overlap + header anchor) | unit (window/overlap/token counts) ✅ |
| image/visual chunks + `captions` join | `chunking/multimodal_chunker.py` | `visual_chunks(ParsedDoc, captions)` | unit ✅ |
| `build_manifests`, `CrossLink` | `chunking/bundle.py` | `build_bundles(...) -> list[BundleManifest]`; teacher⇄activity cross-links | unit (link correctness) ✅ |
| `VectorStore` (OpenAI embed + norm; batching) | `embeddings/embedding_service.py` | `embed(texts) -> np.ndarray`; batch, retry, rate-limit, **incremental by `content_sha`** | unit (fallback), contract (OpenAI) 🟡 |
| model config | `embeddings/model_registry.py` | model name/dim/version registry | unit |
| Chunk/embedding persistence (new) | `database/repositories/*`, `database/migrations/*` | repos for documents, versions, artifacts, images, chunks, embeddings, jobs; pgvector HNSW/IVFFlat | integration (pg) |
| `search, _passes` | `retrieval/vector_search.py` | `search(RetrievalQuery) -> list[RetrievalHit]`; metadata filters | unit ✅ |
| `BM25, rrf_fuse` | `retrieval/hybrid_search.py` | `hybrid(query, filters, k) -> fused` | unit (RRF) ✅ |
| `rerank` (Cohere/cross-encoder/blend) | `retrieval/reranker.py` | `rerank(query, cands, k) -> ranked`; pluggable backend | unit (blend), contract (Cohere) 🟡 |
| `search_linked, _cross, _page_mates, retrieve` | `retrieval/expansion.py` | `retrieve(RetrievalQuery) -> RetrievalResult` (page + cross-link) | unit (expansion) ✅ |
| `ground_stage, section_image, generate_lesson, AuthoredLesson` | `generation/response_generator.py`, `generation/llm_service.py`, `generation/prompt_templates.py` | `generate(LessonRequest) -> GeneratedLesson`; grounded, cited, insufficient-evidence aware | unit (demo), contract (LLM) 🟡 |
| `propose_instrument, render_instrument_diagram` | `generation/illustration.py` | `illustrate(spec) -> image_uri`; corpus-match gate | unit (render), unit (gate) ✅ |
| (new) end-to-end wiring | `orchestration/pipeline.py` | `run_ingest(uri)`, `run_query(q)`, `run_generate(req)` | integration |
| (new) HTTP | `api/routes/*`, `api/schemas/*` | endpoints per spec §10; reuse `core/models` | api tests |
| (new) UI | `frontend/streamlit_app.py` | calls FastAPI only | smoke |
| (new) async ingest | `workers/ingestion_worker.py` | queue-driven, idempotent | integration |
| **Evaluation (NEW, first)** | `tests/evaluation/` | golden `query→expected bundle/section`; precision, recall@k, MRR, NDCG, citation accuracy, faithfulness | the baseline harness |

---

## 3. Interface contracts (stable boundaries)

- **Parser contract:** `parse(DocRef) -> ParsedDoc` — any parser (Docling/PyMuPDF/future) is swappable behind it.
- **Embedder contract:** `embed(list[str]) -> np.ndarray` + `model_registry` — swap `text-embedding-3-large` ↔ Voyage/BGE without touching callers.
- **Retriever contract:** `retrieve(RetrievalQuery) -> RetrievalResult` — dense/hybrid/rerank/expansion hidden behind it.
- **Generator contract:** `generate(LessonRequest) -> GeneratedLesson` — LLM provider swappable (spec §9).
- **Store contract:** repository interfaces so pgvector is the impl, not the API.

These four contracts satisfy spec §9's "change embedding models and LLM providers without rewriting the application."

---

## 4. Preserve-verbatim list (no rewrite without measured evidence)

`reading_order` (band→column), `stage_of`/`STAGES`, token windowing in `_window`/`chunk_document`, lineage ID scheme, `build_manifests` cross-links, caption-then-embed join, `rrf_fuse`, `retrieve` expansion, `generate_lesson` grounding + image attachment, `render_instrument_diagram`. These moved into modules **unchanged**; only I/O (file→GCS/pg) and config (hardcode→`core/config`) are adapted.

## 5. Sequencing note

Build order follows `IMPLEMENTATION_CHECKLIST.md`. Two deviations from a naive port, both mandated by the spec/rules: (1) stand up the **evaluation harness + baseline before** any retrieval tuning; (2) make **ingestion idempotent** (checksum) before wiring workers, so reprocessing is safe.
