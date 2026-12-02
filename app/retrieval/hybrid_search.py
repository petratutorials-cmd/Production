"""Sparse lane (BM25) + Reciprocal Rank Fusion. Ported verbatim from notebook §⑧c.

Dense catches meaning; BM25 catches exact words (labels like 'sound pins'). RRF fuses their ranks —
robust and scale-free. In production the sparse lane can be Postgres full-text; this dependency-free
BM25 keeps the module self-contained and testable.
"""
from __future__ import annotations

import math
import re

import numpy as np


def tokenize(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.docs = [tokenize(d) for d in docs]
        self.k1, self.b = k1, b
        self.N = len(self.docs)
        self.avgdl = sum(len(d) for d in self.docs) / max(1, self.N)
        self.tf: list[dict] = []
        df: dict = {}
        for d in self.docs:
            counts: dict = {}
            for w in d:
                counts[w] = counts.get(w, 0) + 1
            self.tf.append(counts)
            for w in set(d):
                df[w] = df.get(w, 0) + 1
        self.idf = {w: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for w, n in df.items()}

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(self.N)
        for w in tokenize(query):
            idf = self.idf.get(w, 0.0)
            if not idf:
                continue
            for i, counts in enumerate(self.tf):
                f = counts.get(w, 0)
                if f:
                    dl = len(self.docs[i])
                    out[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return out


def _ranks(scores: np.ndarray) -> np.ndarray:
    order = np.argsort(-scores)
    r = np.empty(len(scores), dtype=int)
    r[order] = np.arange(len(scores))
    return r


def rrf_fuse(dense: np.ndarray, sparse: np.ndarray, k: int = 60) -> np.ndarray:
    return 1.0 / (k + 1 + _ranks(dense)) + 1.0 / (k + 1 + _ranks(sparse))
