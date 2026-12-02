# NOTEBOOK_ASSESSMENT.md — ChatterBox Multimodal RAG

**Phase:** 1 (Discovery & Assessment) · **Status:** complete · **Scope:** assessment only — no code refactor, no GCP, original notebook untouched.

**Source of truth:** `KnowledgeBase/ChatterBox_KnowledgeBase_v2_OpenAI.ipynb` (v2, 32 cells, OpenAI + Pydantic + Docling). The v1 notebook (`ChatterBox_KnowledgeBase.ipynb`, local CLIP) is retained for reference but **v2 is the production baseline**.

---

## 0. How this was validated (honesty statement)

Two confidence tiers are used throughout this document, because they drive what is safe to lift as-is vs. what must be baselined first (rules 2 & 16):

- **✅ VALIDATED (offline):** executed top-to-bottom via `nbconvert` with **0 errors** in DEMO mode (no API keys), against the 4 real lesson PDFs in `Lessons/`. Deterministic offline stand-ins replace the paid services so the control flow, data contracts, parsing, chunking, fusion, expansion and assembly are all proven.
- **🟡 NEEDS LIVE VALIDATION:** code-reviewed and correct by construction, but it calls a paid/remote service or downloads a model that the authoring sandbox could not reach. Must be run once on the ChatterBox machine (which has `.venv` + `.env`) before being called "working": **OpenAI embeddings/vision/generation, Docling parsing + figure crops, Cohere rerank, exact tiktoken counts, sentence-transformers cross-encoder.**

No component below is claimed production-ready. "Working" here means "validated at notebook scope in the stated tier."

---

## 1. Existing functionality (end-to-end)

The notebook is a complete multimodal RAG pipeline over Kindergarten lesson PDFs:

`ingest (lineage) → parse (Docling→PyMuPDF) → caption images → chunk (token-aware) → bundle JSON → embed → retrieve (hybrid+rerank+expansion) → grounded generation (+ fresh section diagrams)`

It ingests teacher/activity lesson PDFs, preserves document structure and the image⇄section binding, retrieves the right section's text **and** its diagram, and generates a new, grounded lesson whose sections carry both prose and a correctly-placed image.

---

## 2. Component inventory (notebook → what it does → status)

| # | Notebook component (function/class) | Responsibility | Status |
|---|---|---|---|
| ① | `Settings` (Pydantic) | Typed config: models, token sizes, dpi, flags | ✅ |
| ② | `DocRef, Section, Visual, ImageCaption, ParsedDoc, Chunk, CrossLink, BundleManifest, RetrievalQuery/Hit, Authored*, Gen*, GeneratedLesson, LessonRequest, InstrumentSpec, RetrievedChunk, RetrievalResult` | Data contracts (structured in/out) | ✅ |
| ③ | `discover_documents`, `classify`, `_slug`, `_sha` | Lineage-aware ingestion → `DocRef` (bundle_id, doc_id, source_sha, ingested_at) | ✅ |
| ④ | `parse_with_docling` | Primary parser: layout model → sections/tables/picture-crops | 🟡 |
| ④ | `parse_with_pymupdf` + `reading_order` (band→column) + `is_heading_text`/`SUBHEAD` + `_page_images` | Fallback parser: font-size+sub-heading headings, column-correct reading order, page-image visual unit | ✅ |
| ④ | `parse_document` (dispatcher) | Docling-first, loud fallback, `require_docling` hard-floor | ✅ |
| ④ | `STAGES`, `stage_of` | Header → canonical lesson stage (Listen/Explore/Make/Reflect/…) | ✅ |
| ⑤ | `caption_image` (gpt-4o-mini, structured `ImageCaption` + OCR) | Make images retrievable via vision caption (the multimodal bridge) | 🟡 (demo stand-in ✅) |
| ⑥ | `_window` (token windowing), `enc/dec/ntok` (tiktoken), `chunk_document`, `build_manifests` | Token-aware, header-anchored, overlapped chunks + per-bundle JSON with teacher⇄activity `cross_links` | ✅ (word-estimate; exact tokens 🟡) |
| ⑦ | `VectorStore` (OpenAI `text-embedding-3-large`, L2-norm; TF-IDF demo) | Embedding + cosine | 🟡 (TF-IDF path ✅) |
| ⑧ | `search`, `_passes` | Dense cosine + metadata guardrail filters → `RetrievalHit` | ✅ |
| ⑧b | `search_linked`, `LINKED_STAGES`, `CHUNK_BY_ID` | Cross-link expansion (teacher⇄activity same beat) | ✅ |
| ⑧c | `BM25`, `rrf_fuse`, `rerank` (Cohere/cross-encoder/blend), `retrieve`, `_page_mates`, `_cross` | Hybrid dense+sparse (RRF) → rerank → page + cross-link expansion → `RetrievalResult` | ✅ (lexical/blend rerank; Cohere/cross-encoder 🟡) |
| ⑨ | `ground_stage`, `section_image`, `generate_lesson` (LLM authors prose via `AuthoredLesson` structured output; pipeline attaches `grounded_from` + `image_ref`/`image_path`) | Grounded generation with section-bound text + image, fully traceable | ✅ (demo stand-in; live LLM 🟡) |
| ⑨b | `propose_instrument` (`InstrumentSpec`), `render_instrument_diagram` (matplotlib) | Draw a fresh labeled diagram when the new instrument has no corpus match; place into visual beats | ✅ (demo spec; live proposal 🟡) |

---

## 3. Confirmed-working results (measured, offline tier)

- **Parsing / reading order:** the band→column reader fixed multi-column body scatter. Teacher⇄activity **cross-links are clean**: *Rumble Shaker* pairs on `listen, explore, make, reflect` (4); *Rainstorm* on `listen, explore, make` (3 — correct, its 1-page activity guide has no Reflect section). Header fix recovered **12 `Step-N` sub-headings** (3/doc).
- **Chunking:** token-aware windowing (window=256, overlap=48). Measured text-chunk tokens **min 9 / mean 95 / max 211** (word-estimate; tiktoken for exact). Header travels into every window; overlap carries continuity.
- **Retrieval:** hybrid BM25+dense (RRF, k=60) + pluggable rerank + page/cross-link expansion returns a section's text **with** its `page_image` diagram and the other-audience counterpart.
- **Generation:** structured-output lesson validated into `GeneratedLesson`; **all 16 sections grounded** and image-bound; fresh "Thunder Rumbler" diagram drawn and placed in the 4 visual sections when no corpus match.
- **Integrity:** every run writes bundle JSON to `_kb_index_v2/`; `content_sha` on every chunk; lineage (`source_path`, `source_sha`, `ingested_at`) on every record.

## 4. High-performing approaches (preserve — rule 3)

1. **Path-derived, hierarchical lineage IDs:** `bundle = grade.program.lesson`; `doc_id = bundle:doc_kind`; `chunk_id = doc_id#stage.sec.part`; `page_id = doc_id@pN`. Readable, sortable, join-ready — the backbone of traceability and the image⇄section binding.
2. **Structure-aware, token-aware chunking:** split on real headings (not fixed size), header-anchored, token-budgeted with overlap. Cheap and section-coherent for templated docs.
3. **Band→column reading order** for multi-column designed pages — the fix that makes stage pairing correct.
4. **Caption-then-embed multimodal bridge:** vision caption (purpose + OCR'd labels) embedded in the **same** text space → images retrievable by text, and placeable per section. (OpenAI has no image-embedding endpoint; this is the correct substitute.)
5. **Hybrid (dense+BM25/RRF) + rerank + page/cross-link expansion** — the four-move retrieval that keeps results sectional.
6. **Structured-output, grounded generation where the LLM writes prose only** — images/refs attached deterministically by the pipeline, so figures can't be hallucinated or misplaced.
7. **Docling-primary / PyMuPDF last-resort with a loud fallback** and `require_docling` floor.

## 5. Known limitations (→ production work)

- **In-memory store (numpy / TF-IDF)** — no persistence, no scale. → **pgvector** (spec §8).
- **Artifacts are local JSON files** (`_kb_index_v2/`). → GCS parsed-artifact bucket + Postgres metadata (spec §6/§8).
- **No evaluation harness.** No precision/recall@k/MRR/NDCG/faithfulness yet. **A baseline must be established before optimizing retrieval** (spec §14/§16, rule 3).
- **Live paths unverified in sandbox** (OpenAI, Docling, Cohere, tiktoken) — must be run once on the ChatterBox `.venv`.
- **Docling figure detection on vector line-art is unconfirmed** — §④b diagnostic exists to settle it; page-image fallback is currently used.
- **No API, auth, async, rate-limiting, observability, governance** — all production additions.
- **Single-tenant, small-corpus assumptions**; no duplicate-detection/idempotency across runs yet (re-ingests unchanged PDFs).
- **Fresh diagrams** use a generic matplotlib instrument shape — fine for drafts, not final art.

## 6. Dependencies (observed)

**Core:** python ≥3.11, `pydantic` 2.x, `openai` (SDK 1.x+), `pymupdf`, `numpy`, `pandas`.
**Chunking/retrieval:** `tiktoken` (exact tokens; word-estimate fallback), `scikit-learn` (TF-IDF demo).
**Optional / recommended:** `docling` (primary parser), `sentence-transformers` (cross-encoder rerank, optional CLIP/ColPali pixel lane), `cohere` (rerank), `matplotlib` (fresh diagrams).
**Build/test:** `nbformat`, `nbconvert`, `ipykernel`.

**Models:** embeddings `text-embedding-3-large` (3072-d); vision `gpt-4o-mini`; generation `gpt-4o-mini`; rerank `rerank-3.5` (Cohere) or `cross-encoder/ms-marco-MiniLM-L-6-v2`. Secrets: `OPENAI_API_KEY` (required), `COHERE_API_KEY` (optional).

## 7. Components requiring refactoring

All of §2 is notebook-shaped (globals, inline demo fallbacks, file-based store). Everything maps cleanly to the module layout in `MODULARIZATION_PLAN.md`; the **validated logic is preserved verbatim** inside those modules, with three substitutions driven by measured limitations: file JSON → GCS+Postgres, in-memory vectors → pgvector, env config → `core/config` + Secret Manager. No validated algorithm is replaced.

## 8. Recommended production implementation (summary)

Adopt the spec's target architecture (GCS → parse → JSON artifacts → chunk → embed → pgvector → retrieve/rerank → generate → FastAPI → Streamlit), but **preserve the seven high-performing approaches above verbatim** and **build the evaluation harness + baseline first** (Phase 1.5) so later swaps (embedder, reranker, index type) are decided by numbers, not assumptions. Detailed mapping and sequencing: see `MODULARIZATION_PLAN.md` and `IMPLEMENTATION_CHECKLIST.md`.
