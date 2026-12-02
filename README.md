# ChatterBox RAG — Production

Modular, testable, GCP-deployable multimodal RAG platform — a refactor of the validated notebook
(`../KnowledgeBase/ChatterBox_KnowledgeBase_v2_OpenAI.ipynb`). The high-performing notebook logic is
preserved verbatim inside typed modules; only I/O (files → GCS/pgvector) and config (hardcode →
`core/config`) were adapted.

> **Status:** Phases 1–6 scaffolded. Pure-logic modules + API + offline tests run green. Live paths
> (OpenAI, Docling, Cohere, pgvector) are code-complete and need one run on a machine with the keys/DB.
> **No GCP is provisioned** — Terraform is review-only until explicitly authorized (rule 15).

## Layout
```
app/
  core/        config, logging, models (shared Pydantic contracts)
  ingestion/   lineage, gcs_client (local fallback), document_ingestion (idempotent)
  parsing/     pdf_parser (dispatcher), docling_parser, pymupdf_parser, reading_order, stages,
               image_extractor (vision captioner), json_schema
  chunking/    text_chunker (token windowing), multimodal_chunker, bundle (cross-links)
  embeddings/  embedding_service (OpenAI + TF-IDF fallback), model_registry
  database/    connection, models (pgvector), repositories, migrations/001_init.sql
  retrieval/   vector_search, hybrid_search (BM25+RRF), reranker, expansion (page + cross-link)
  generation/  llm_service, prompt_templates, response_generator, illustration
  orchestration/pipeline.py   api/ (routes, schemas)   main.py
frontend/      streamlit_app.py        workers/ ingestion_worker.py
terraform/     modules/ + environments/{dev,staging,prod}
tests/         unit/ integration/ api/ evaluation/
Dockerfile{,.frontend,.worker}  docker-compose.yml  .github/workflows/  docs/
```

## Run locally
```bash
make install
export CHATTERBOX_OPENAI_API_KEY=sk-...        # optional; omit for offline/demo mode
export CHATTERBOX_CORPUS_ROOT=../              # a folder containing Lessons/<lesson>/*.pdf
make test                                      # offline unit + api tests
make up                                        # docker compose: pgvector + api + frontend
# or: make run  (api on :8080)   make frontend  (streamlit on :8501)
```

## API (`/api/v1`)
`POST /documents/ingest` · `GET /documents` · `GET /documents/{bundle_id}` ·
`POST /retrieval/search` · `POST /retrieval/hybrid-search` · `POST /chat` ·
`POST /lessons/generate` · `GET /health` · `GET /ready` · `GET /metrics`

## Keys / services
- **`OPENAI_API_KEY`** (required for live embeddings/vision/generation; offline falls back to TF-IDF + stand-ins).
- **`COHERE_API_KEY`** (optional, best reranker). `docling` (primary parser) and `tiktoken` (exact tokens) are installs, not keys.

## Docs
`docs/NOTEBOOK_ASSESSMENT.md` · `docs/MODULARIZATION_PLAN.md` · `docs/IMPLEMENTATION_CHECKLIST.md` · `docs/ARCHITECTURE.md`

## Evaluation baseline (do before tuning — spec §14)
```bash
python scripts/run_eval.py --corpus ../    # precision/recall@k, MRR, NDCG over tests/evaluation/golden.json
```
