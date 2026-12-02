"""Headless ingestion worker — build the knowledge base without the UI. Spec §12/§14.

Idempotent: unchanged documents (same checksum) and unchanged chunks (same content_sha + model) are
skipped. The corpus root may be a local folder or a gs:// bucket root (with CHATTERBOX_USE_GCS=1).

  # build in-memory + write bundle manifests locally (no DB, works offline):
  python -m workers.ingestion_worker --corpus C:\\Users\\User\\Documents\\ChatterBox

  # build AND persist chunks+embeddings into Cloud SQL / pgvector (needs OpenAI key + DB reachable):
  python -m workers.ingestion_worker --corpus C:\\Users\\User\\Documents\\ChatterBox --persist

  # straight from GCS:
  CHATTERBOX_USE_GCS=1 python -m workers.ingestion_worker --corpus gs://chatterbox-dev-pdfs --persist
"""
from __future__ import annotations

import argparse
import json

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.ingestion.kb_builder import build_knowledge_base

log = get_logger("worker")


def run(corpus_root: str, index_dir: str = "_index", persist: bool = False) -> dict:
    _pipeline, summary = build_knowledge_base(
        corpus_root, settings=get_settings(), index_dir=index_dir, persist=persist
    )
    log.info("worker finished: %s", summary)
    return summary


def main() -> None:
    configure_logging()
    ap = argparse.ArgumentParser(description="ChatterBox ingestion worker")
    ap.add_argument("--corpus", required=True, help="local root containing Lessons/<lesson>/*.pdf, or a gs:// root")
    ap.add_argument("--index-dir", default="_index")
    ap.add_argument("--persist", action="store_true", help="persist documents/chunks/embeddings to Cloud SQL (pgvector)")
    args = ap.parse_args()
    summary = run(args.corpus, args.index_dir, persist=args.persist)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
