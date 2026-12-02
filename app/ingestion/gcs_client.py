"""GCS client with a local-filesystem fallback for dev. Spec §4/§5.

In GCP this wraps google-cloud-storage. For local development (no GCS), `gs://` is simulated under a
local root so the same code path runs end-to-end. Never store large PDFs in the DB — only references.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path


class StorageClient:
    def __init__(self, local_root: str | None = None):
        self.local_root = Path(local_root or os.getenv("CHATTERBOX_LOCAL_STORAGE", "./_storage"))

    # ---- helpers ----
    def _local(self, uri: str) -> Path:
        if uri.startswith("gs://"):
            return self.local_root / uri[len("gs://") :]
        return Path(uri)

    def _gcs(self):
        from google.cloud import storage

        return storage.Client()

    def exists(self, uri: str) -> bool:
        if uri.startswith("gs://") and os.getenv("CHATTERBOX_USE_GCS") == "1":
            bucket, _, blob = uri[5:].partition("/")
            return self._gcs().bucket(bucket).blob(blob).exists()
        return self._local(uri).exists()

    def download(self, uri: str, dest: str) -> str:
        dest_path = Path(dest)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        if uri.startswith("gs://") and os.getenv("CHATTERBOX_USE_GCS") == "1":
            bucket, _, blob = uri[5:].partition("/")
            self._gcs().bucket(bucket).blob(blob).download_to_filename(str(dest_path))
        else:
            shutil.copyfile(self._local(uri), dest_path)
        return str(dest_path)

    def upload(self, src: str, uri: str) -> str:
        if uri.startswith("gs://") and os.getenv("CHATTERBOX_USE_GCS") == "1":
            bucket, _, blob = uri[5:].partition("/")
            self._gcs().bucket(bucket).blob(blob).upload_from_filename(src)
        else:
            target = self._local(uri)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
        return uri

    def read_bytes(self, uri: str) -> bytes:
        if uri.startswith("gs://") and os.getenv("CHATTERBOX_USE_GCS") == "1":
            bucket, _, blob = uri[5:].partition("/")
            return self._gcs().bucket(bucket).blob(blob).download_as_bytes()
        return self._local(uri).read_bytes()

    def mirror_lessons(self, root_uri: str, dest: str | Path) -> int:
        """Download every gs://…/Lessons/<lesson>/*.pdf under root_uri into dest/Lessons/<lesson>/…

        Returns the number of PDFs mirrored. Real GCS only (CHATTERBOX_USE_GCS=1); for the simulated
        local-mirror mode the caller points discovery straight at the local root instead.
        """
        bucket_name, _, prefix = root_uri[len("gs://"):].partition("/")
        base = (prefix.rstrip("/") + "/Lessons/") if prefix else "Lessons/"
        dest_path = Path(dest)
        n = 0
        for blob in self._gcs().bucket(bucket_name).list_blobs(prefix=base):
            if not blob.name.lower().endswith(".pdf"):
                continue
            idx = blob.name.find("Lessons/")
            out = dest_path / blob.name[idx:]  # -> dest/Lessons/<lesson>/<file>.pdf
            out.parent.mkdir(parents=True, exist_ok=True)
            blob.download_to_filename(str(out))
            n += 1
        return n
