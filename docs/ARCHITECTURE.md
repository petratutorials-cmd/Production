# Architecture (Phase 2 snapshot)

```
PDFs in GCS ──► ingestion (lineage, checksum-idempotent) ──► parsing (Docling→PyMuPDF)
   └─► parsed JSON artifacts (GCS, versioned schema)
         └─► chunking (token-aware, header-anchored, overlap) + vision captions (multimodal bridge)
               └─► embeddings (text-embedding-3-large) ──► PostgreSQL + pgvector (HNSW)
                     └─► retrieval: hybrid (dense+BM25/RRF) → rerank → page + cross-link expansion
                           └─► generation (grounded, structured outputs, section-bound images)
                                 └─► FastAPI ──► Streamlit
```

## Stable contracts (swap impls, not callers)
- Parser: `parse(local_path, raster_dir) -> ParsedDoc`
- Embedder: `VectorStore.sims(text)` / pgvector `knn()`
- Retriever: `Retriever.retrieve(RetrievalQuery) -> RetrievalResult`
- Generator: `generate_lesson(LessonRequest, Retriever, Settings) -> GeneratedLesson`

## Key decisions (ADRs)
- ADR-001 Preserve notebook logic verbatim; replace only I/O + config.
- ADR-002 OpenAI has no image embeddings → caption-then-embed bridge (ColPali optional pixel lane).
- ADR-003 pgvector HNSW for cosine; IVFFlat only for very large write-heavy corpora.
- ADR-004 LLM writes prose only; grounding + image placement are deterministic (no hallucinated figures).
- ADR-005 Evaluation baseline before retrieval tuning.
