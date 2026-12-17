"""Vector index used for concept retrieval, exemplar retrieval and duplicate search.

Embeddings: a hybrid sparse representation (word 1-2 gram TF-IDF + character
3-5 gram TF-IDF, concatenated and L2-normalised).  It needs no model download,
is deterministic, and handles maths notation ("x^2", "5/18") that sentence
embedders often blur.  If `sentence-transformers` is installed and the
environment variable CATQGEN_EMBEDDER names a model, a dense embedding is
concatenated as a third block (see `DenseEmbedder`).

Search: FAISS `IndexFlatIP` (exact inner product == cosine on normalised
vectors).  If FAISS is unavailable we fall back to numpy, with identical
results.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

try:  # pragma: no cover - exercised implicitly
    import faiss  # type: ignore
except Exception:  # pragma: no cover
    faiss = None


@dataclass
class Hit:
    doc_id: str
    score: float
    payload: dict[str, Any]


class DenseEmbedder:  # pragma: no cover - optional dependency
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)

    def __call__(self, texts: Sequence[str]) -> np.ndarray:
        return np.asarray(self.model.encode(list(texts), normalize_embeddings=True), dtype="float32")


class HybridIndex:
    def __init__(self, word_weight: float = 0.6, char_weight: float = 0.4):
        self.word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w+\b")
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.ww, self.cw = word_weight, char_weight
        self.ids: list[str] = []
        self.payloads: list[dict[str, Any]] = []
        self.dense = None
        name = os.environ.get("CATQGEN_EMBEDDER")
        if name:
            try:
                self.dense = DenseEmbedder(name)
            except Exception:
                self.dense = None
        self._index = None
        self._matrix: np.ndarray | None = None

    # ------------------------------------------------------------------ build
    def fit(self, ids: Sequence[str], texts: Sequence[str], payloads: Sequence[dict] | None = None) -> "HybridIndex":
        self.ids = list(ids)
        self.payloads = list(payloads) if payloads is not None else [{} for _ in ids]
        self.word.fit(texts)
        self.char.fit(texts)
        mat = self.embed(texts)
        self._matrix = mat
        if faiss is not None:
            self._index = faiss.IndexFlatIP(mat.shape[1])
            self._index.add(mat)
        return self

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        w = self.word.transform(texts).toarray() * np.sqrt(self.ww)
        c = self.char.transform(texts).toarray() * np.sqrt(self.cw)
        blocks = [w, c]
        if self.dense is not None:
            blocks.append(self.dense(texts))
        mat = np.hstack(blocks).astype("float32")
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return mat / norms

    # ----------------------------------------------------------------- search
    def search(self, query: str, k: int = 5, filter_fn=None) -> list[Hit]:
        return self.search_many([query], k=k, filter_fn=filter_fn)[0]

    def search_many(self, queries: Sequence[str], k: int = 5, filter_fn=None) -> list[list[Hit]]:
        if not self.ids:
            return [[] for _ in queries]
        q = self.embed(queries)
        kk = len(self.ids) if filter_fn else min(k, len(self.ids))
        if self._index is not None:
            scores, idx = self._index.search(q, kk)
        else:
            sims = q @ self._matrix.T  # type: ignore[union-attr]
            idx = np.argsort(-sims, axis=1)[:, :kk]
            scores = np.take_along_axis(sims, idx, axis=1)
        out = []
        for srow, irow in zip(scores, idx):
            hits = []
            for s, i in zip(srow, irow):
                if i < 0:
                    continue
                h = Hit(self.ids[i], float(s), self.payloads[i])
                if filter_fn is None or filter_fn(h):
                    hits.append(h)
                if len(hits) == k:
                    break
            out.append(hits)
        return out

    def similarity(self, a: str, b: str) -> float:
        m = self.embed([a, b])
        return float(m[0] @ m[1])
