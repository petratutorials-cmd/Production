-- Initial schema — ChatterBox RAG. Spec §8. Apply with:  psql "$DATABASE_URL" -f 001_init.sql
-- Idempotent. Large binaries live in GCS; only references + metadata + embeddings are stored here.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    document_id        TEXT PRIMARY KEY,
    bundle_id          TEXT NOT NULL,
    doc_id             TEXT NOT NULL,
    doc_kind           TEXT NOT NULL,
    audience           TEXT NOT NULL,
    source_uri         TEXT NOT NULL,
    source_filename    TEXT NOT NULL,
    file_checksum      TEXT NOT NULL,
    file_size          BIGINT DEFAULT 0,
    mime_type          TEXT DEFAULT 'application/pdf',
    document_version   INT  DEFAULT 1,
    processing_status  TEXT DEFAULT 'pending',
    parser_version     TEXT DEFAULT '',
    pipeline_version   TEXT DEFAULT '',
    ingestion_timestamp TIMESTAMPTZ DEFAULT now(),
    CONSTRAINT uq_doc_identity UNIQUE (file_checksum, bundle_id, doc_kind)
);
CREATE INDEX IF NOT EXISTS ix_documents_bundle  ON documents(bundle_id);
CREATE INDEX IF NOT EXISTS ix_documents_status  ON documents(processing_status);
CREATE INDEX IF NOT EXISTS ix_documents_sha     ON documents(file_checksum);

CREATE TABLE IF NOT EXISTS parsed_artifacts (
    id               BIGSERIAL PRIMARY KEY,
    document_id      TEXT REFERENCES documents(document_id) ON DELETE CASCADE,
    document_version INT DEFAULT 1,
    gcs_uri          TEXT NOT NULL,
    schema_version   TEXT NOT NULL,
    parser           TEXT NOT NULL,
    created_at       TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS images (
    image_id      TEXT PRIMARY KEY,
    document_id   TEXT REFERENCES documents(document_id) ON DELETE CASCADE,
    page_number   INT NOT NULL,
    gcs_uri       TEXT NOT NULL,
    kind          TEXT NOT NULL,
    caption       TEXT DEFAULT '',
    ocr_text      TEXT DEFAULT '',
    metadata_json JSONB DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id          TEXT PRIMARY KEY,
    document_id       TEXT REFERENCES documents(document_id) ON DELETE CASCADE,
    bundle_id         TEXT NOT NULL,
    doc_id            TEXT NOT NULL,
    doc_kind          TEXT NOT NULL,
    audience          TEXT NOT NULL,
    modality          TEXT NOT NULL,
    stage             TEXT NOT NULL,
    page_no           INT NOT NULL,
    page_id           TEXT NOT NULL,
    parent_chunk_id   TEXT,
    content           TEXT NOT NULL,
    n_tokens          INT DEFAULT 0,
    content_sha       TEXT NOT NULL,
    embedding_model   TEXT DEFAULT '',
    embedding_version TEXT DEFAULT '',
    image_uri         TEXT,
    embedding         vector(3072)
);
CREATE INDEX IF NOT EXISTS ix_chunks_bundle   ON chunks(bundle_id);
CREATE INDEX IF NOT EXISTS ix_chunks_stage    ON chunks(stage);
CREATE INDEX IF NOT EXISTS ix_chunks_audience ON chunks(audience);
CREATE INDEX IF NOT EXISTS ix_chunks_modality ON chunks(modality);
CREATE INDEX IF NOT EXISTS ix_chunks_page     ON chunks(page_id);
CREATE INDEX IF NOT EXISTS ix_chunks_sha      ON chunks(content_sha);
-- Full-text (Postgres) sparse lane companion to the dense vector lane:
CREATE INDEX IF NOT EXISTS ix_chunks_fts ON chunks USING gin (to_tsvector('english', content));
-- Vector index: HNSW for cosine.
-- NOTE: pgvector's hnsw/ivfflat indexes cap the `vector` type at 2000 dims, but our embeddings are
-- 3072-d (text-embedding-3-large). We keep full precision in the `embedding vector(3072)` column and
-- build the index over a half-precision cast (`halfvec`, supported up to 4000 dims). Recall loss is
-- negligible for cosine on normalized embeddings. The KNN query uses the same cast so the index is hit.
-- Requires pgvector >= 0.7 (Cloud SQL PG16 ships a newer build).
CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw
    ON chunks USING hnsw ((embedding::halfvec(3072)) halfvec_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE TABLE IF NOT EXISTS cross_links (
    id                BIGSERIAL PRIMARY KEY,
    bundle_id         TEXT NOT NULL,
    stage             TEXT NOT NULL,
    teacher_chunk_id  TEXT NOT NULL,
    activity_chunk_id TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_cross_links_bundle ON cross_links(bundle_id);

CREATE TABLE IF NOT EXISTS processing_jobs (
    id          BIGSERIAL PRIMARY KEY,
    document_id TEXT NOT NULL,
    kind        TEXT NOT NULL,
    status      TEXT DEFAULT 'queued',
    attempts    INT DEFAULT 0,
    error       TEXT DEFAULT '',
    created_at  TIMESTAMPTZ DEFAULT now(),
    updated_at  TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_jobs_status ON processing_jobs(status);
