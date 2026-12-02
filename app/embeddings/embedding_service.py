"""Embedding service. Ported from notebook §⑦.

Primary: OpenAI `text-embedding-3-large` (batched, L2-normalized so cosine == dot). Offline fallback:
a deterministic TF-IDF space so retrieval behaves without a key. In production the normalized vectors
are persisted to pgvector (see app/database/repositories); this in-memory store backs tests and the
single-node path. The `sims(text)` interface is what retrieval depends on — swap the impl, not callers.
"""
from __future__ import annotations

import numpy as np

from app.core.config import Settings
from app.core.models import Chunk


class VectorStore:
    def __init__(self, chunks: list[Chunk], settings: Settings):
        self.chunks = chunks
        self.settings = settings
        texts = [c.text for c in chunks]
        if settings.openai_live:
            self.mode = "openai"
            self._client = None
            vecs: list[list] = []
            for i in range(0, len(texts), 128):
                vecs += [e.embedding for e in self._embed(texts[i : i + 128])]
            matrix = np.array(vecs, dtype="float32")
            self.matrix = matrix / (np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-9)
        else:
            from sklearn.feature_extraction.text import TfidfVectorizer

            self.mode = "tfidf"
            self._vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
            self.matrix = self._vec.fit_transform(texts)

    def _openai(self):
        from openai import OpenAI

        if self._client is None:
            self._client = OpenAI(api_key=self.settings.openai_api_key)
        return self._client

    def _embed(self, texts: list[str]):
        return self._openai().embeddings.create(model=self.settings.embed_model, input=texts).data

    def query_vector(self, text: str):
        if self.mode == "openai":
            e = np.array(self._embed([text])[0].embedding, dtype="float32")
            return e / (np.linalg.norm(e) + 1e-9)
        return self._vec.transform([text])

    def sims(self, text: str) -> np.ndarray:
        q = self.query_vector(text)
        if self.mode == "openai":
            return self.matrix @ q
        from sklearn.metrics.pairwise import cosine_similarity

        return cosine_similarity(q, self.matrix)[0]
