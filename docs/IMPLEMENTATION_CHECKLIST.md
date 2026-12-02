# IMPLEMENTATION_CHECKLIST.md — ChatterBox RAG → Production

Living checklist (rule: maintain and update as we progress). `[x]` done · `[~]` in progress · `[ ]` not started · `[!]` needs approval/cost gate.

---

## Phase 1 — Discovery & Assessment  `[x] COMPLETE`
- [x] Inspect repository & folder structure on device (`ChatterBox/`: Lessons, KnowledgeBase, _kb_index(_v2), Production, .venv, .env)
- [x] Identify the working notebook & all implemented approaches (v2, 32 cells)
- [x] Record dependencies, model names, parameters, offline-validated results
- [x] `docs/NOTEBOOK_ASSESSMENT.md`
- [x] `docs/MODULARIZATION_PLAN.md` (every component → module)
- [x] `docs/IMPLEMENTATION_CHECKLIST.md` (this file)
- [x] `README.md` (status + how we work)
- [ ] **APPROVAL GATE →** confirm plan before Phase 1.5 / Phase 2

## Phase 1.5 — Evaluation baseline (do BEFORE tuning) `[ ]`
- [ ] Golden set: `query → expected bundle/section` for the current 2 lessons
- [ ] Metrics harness: precision, recall@k, MRR, NDCG, citation accuracy, faithfulness
- [ ] Record baseline numbers for the notebook pipeline (offline + one live run)
- [ ] `docs/EVALUATION_BASELINE.md`

## Phase 2 — Architecture & contracts `[ ]`
- [ ] Finalize data contracts in `core/models.py` + versioned `parsing/json_schema.py`
- [ ] Lineage model (document_id, version, checksum, status, parser/pipeline version)
- [ ] Database schema (ERD) for documents/versions/artifacts/images/chunks/embeddings/jobs/evals
- [ ] API contracts (OpenAPI sketch)
- [ ] `docs/ARCHITECTURE.md` + ADRs in `docs/adr/`

## Phase 3 — GCP foundation `[!] cost gate — needs explicit authorization`
- [ ] Inspect existing GCP project/billing; reuse where possible (avoid duplication)
- [ ] Terraform skeleton: modules + `environments/{dev,staging,prod}`, remote state + locking + encryption
- [ ] GCS buckets (PDFs / parsed-JSON / images / eval-outputs)
- [ ] Cloud SQL Postgres + pgvector; KMS; Secret Manager; Artifact Registry; IAM least-privilege; private networking; logging/monitoring
- [ ] Workload Identity Federation for GitHub Actions (no long-lived keys)

## Phase 4 — Pipeline modularization (preserve validated logic) `[ ]`
- [ ] `core/` (config, logging, security, models)
- [ ] `ingestion/` (idempotent, checksum, status, GCS)
- [ ] `parsing/` (dispatcher + docling + pymupdf + reading_order + stages + captioner + json_schema)
- [ ] `chunking/` (token windowing + multimodal + bundle/cross-links)
- [ ] `embeddings/` (service + registry + incremental by content_sha)
- [ ] `database/` (connection, repositories, migrations, pgvector index choice by measurement)
- [ ] `retrieval/` (vector + hybrid/RRF + reranker + expansion)
- [ ] `generation/` (llm_service + prompts + response_generator + illustration)
- [ ] `orchestration/pipeline.py`
- [ ] Unit + integration tests per module; re-run eval → compare to baseline

## Phase 5 — API & frontend `[ ]`
- [ ] FastAPI (documents, retrieval, chat, health/ready/metrics; Pydantic validation; auth; tracing; versioning)
- [ ] Streamlit (chat, document select/filter, citations, page refs, result inspection, ingest UI) — via API only
- [ ] API + smoke tests

## Phase 6 — Docker & CI/CD `[ ]`
- [ ] Dockerfiles (multi-stage, non-root, pinned, healthchecks) + docker-compose
- [ ] GitHub Actions: CI (lint/format/type/tests/scan/build), Terraform (fmt/validate/plan/approve/apply), deploy (SHA-tagged → Artifact Registry → runtime → post-deploy health)

## Phase 7 — Production hardening `[ ]`
- [ ] Security (IAM, private db, encryption, secrets, input/upload validation, audit logs)
- [ ] Reliability (retries, DLQ, idempotency, timeouts, backups, DR)
- [ ] Observability (structured logs, tracing, metrics: retrieval/embed/LLM latency, tokens, cost, errors)
- [ ] RAG evaluation in CI (gate on baseline); load testing
- [ ] Governance (versioning: doc/pipeline/model/embedding; retention; deletion + vector cleanup; reproducibility)

---

### Standing gates (rules 15 & 16)
- No GCP resource or cost without **explicit authorization**.
- No component marked production-ready without tests + validation.
- Original notebook is never overwritten; validated logic is preserved unless numbers justify change.
