# Build the knowledge base (headless — no Streamlit)

The ingestion worker builds the KB (parse → caption → chunk → bundle → embed) and, with `--persist`,
writes documents + chunks + **embeddings** into your Cloud SQL / pgvector instance. Idempotent:
unchanged PDFs (same checksum) and unchanged chunks (same content hash + model) are skipped.

## Prerequisites for a persisted build
- `pip install -e .` done (installs `psycopg`, `pgvector`, `google-cloud-storage`, …).
- **OpenAI key** — persistence stores real 3072-d embeddings, so `CHATTERBOX_OPENAI_API_KEY` must be set
  (the TF-IDF offline fallback can't be stored in a pgvector column; the worker refuses it clearly).
- **Database reachable + schema applied** — start the Cloud SQL Auth Proxy and point the app at it:
  ```powershell
  cloud-sql-proxy <CONNECTION_NAME>        # from: terraform output -raw db_connection_name
  ```
  Schema must exist (run `001_init.sql` once — see PHASE3_RUNBOOK §6).

## Environment
```
CHATTERBOX_OPENAI_API_KEY=sk-...
CHATTERBOX_DATABASE_URL=postgresql+psycopg://chatterbox:<password>@127.0.0.1:5432/chatterbox
# <password> = gcloud secrets versions access latest --secret=db-password
```

## Run it

Local corpus → Cloud SQL:
```powershell
python -m workers.ingestion_worker --corpus C:\Users\User\Documents\ChatterBox --persist
```

Straight from a GCS bucket → Cloud SQL (needs `gcloud auth application-default login` for read access):
```powershell
$env:CHATTERBOX_USE_GCS = "1"
python -m workers.ingestion_worker --corpus gs://chatterbox-dev-pdfs --persist
```

Build only, no DB (in-memory + local bundle manifests, works offline):
```powershell
python -m workers.ingestion_worker --corpus C:\Users\User\Documents\ChatterBox
```

On success it prints a summary, e.g. `{"chunks": 142, "bundles": 2, "documents": 4,
"persisted": {"documents": 4, "chunks": 142, "cross_links": 7}}`.

## Verify in the database
```sql
SELECT count(*) FROM documents;
SELECT count(*) FROM chunks WHERE embedding IS NOT NULL;
SELECT bundle_id, count(*) FROM cross_links GROUP BY 1;
-- sanity KNN (the halfvec index is used automatically):
-- SELECT chunk_id FROM chunks ORDER BY embedding::halfvec(3072) <=> (SELECT embedding::halfvec(3072) FROM chunks LIMIT 1) LIMIT 5;
```

## Note — retrieval still reads the in-memory store
This populates the database. Making the **API query pgvector** (instead of rebuilding an in-memory
index per process) is the companion change — `chunk_repository.knn()` is ready; wiring the retriever to
call it is the next step. Ask me and I'll switch retrieval over to the DB.
