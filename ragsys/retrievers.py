"""
Retrievers share one interface: index(docs) once, then search(query, k)

search returns (doc_index, score) pairs, best first. For QASPER, docs are one
paper's paragraphs, so doc_index is the paragraph id
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Protocol

import numpy as np

from .text import tokenize


class Retriever(Protocol):
    name: str

    def index(self, docs: list[str]) -> None: ...

    def search(self, query: str, k: int) -> list[tuple[int, float]]: ...


def _top_k(scores: np.ndarray, k: int) -> list[tuple[int, float]]:
    # Stable sort: ties keep document order, so rankings are deterministic
    idx = np.argsort(-scores, kind="stable")[:k]
    return [(int(i), float(scores[i])) for i in idx]


class BM25:
    """
    Okapi BM25 over an inverted index

    score(q, d) = sum over query terms t of
        idf(t) * tf(t,d) * (k1 + 1) / (tf(t,d) + k1 * (1 - b + b * |d| / avgdl))
    idf(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
    """

    def __init__(self, k1: float = 1.2, b: float = 0.75, stem: bool = True, remove_stopwords: bool = True):
        self.k1, self.b = k1, b
        self.stem, self.remove_stopwords = stem, remove_stopwords
        self.name = f"bm25(k1={k1},b={b})"

    def _tok(self, text: str) -> list[str]:
        return tokenize(text, self.stem, self.remove_stopwords)

    def index(self, docs: list[str]) -> None:
        self.n_docs = len(docs)
        doc_lens = np.zeros(self.n_docs, dtype=np.float32)
        postings: dict[str, tuple[list[int], list[int]]] = {}
        for i, doc in enumerate(docs):
            tokens = self._tok(doc)
            doc_lens[i] = len(tokens)
            for term, tf in Counter(tokens).items():
                ids, tfs = postings.setdefault(term, ([], []))
                ids.append(i)
                tfs.append(tf)
        avgdl = float(doc_lens.mean()) if self.n_docs else 0.0
        # Per-doc length normalisation
        self._norm = self.k1 * (1 - self.b + self.b * doc_lens / max(avgdl, 1e-9))
        self._postings = {
            term: (np.asarray(ids, dtype=np.int32), np.asarray(tfs, dtype=np.float32))
            for term, (ids, tfs) in postings.items()
        }
        self._idf = {
            term: math.log(1 + (self.n_docs - len(ids) + 0.5) / (len(ids) + 0.5))
            for term, (ids, _) in self._postings.items()
        }

    def scores(self, query: str) -> np.ndarray:
        scores = np.zeros(self.n_docs, dtype=np.float32)
        for term in self._tok(query):
            if term not in self._postings:
                continue
            ids, tfs = self._postings[term]
            scores[ids] += self._idf[term] * tfs * (self.k1 + 1) / (tfs + self._norm[ids])
        return scores

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        return _top_k(self.scores(query), k)


class DenseRetriever:
    """
    Bi-encoder retrieval: cosine similarity between normalised embeddings, exact search in FAISS
    """

    def __init__(self, encoder, batch_size: int = 128):
        self.encoder = encoder
        self.batch_size = batch_size
        self.name = f"dense({encoder.name})"

    def index(self, docs: list[str]) -> None:
        import faiss

        emb = self.encoder.encode(docs, self.batch_size)
        self._index = faiss.IndexFlatIP(emb.shape[1])
        self._index.add(emb)

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        k = min(k, self._index.ntotal)
        if k == 0:
            return []
        q = self.encoder.encode([query], self.batch_size)
        scores, ids = self._index.search(q, k)
        return [(int(i), float(s)) for i, s in zip(ids[0], scores[0])]


class HybridRRF:
    """
    Reciprocal rank fusion of several retrievers

    score(d) = sum over retrievers r of 1 / (k_rrf + rank_r(d)), ranks starting at 1
    Each retriever contributes its top `depth` results; a doc missing from a list gets nothing from it
    Uses ranks only, so BM25 and cosine scores need no normalisation
    """

    def __init__(self, retrievers: list[Retriever], k_rrf: int = 60, depth: int = 100):
        self.retrievers = retrievers
        self.k_rrf, self.depth = k_rrf, depth
        self.name = f"rrf(k={k_rrf}; " + " + ".join(r.name for r in retrievers) + ")"

    def index(self, docs: list[str]) -> None:
        for r in self.retrievers:
            r.index(docs)

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        fused: dict[int, float] = {}
        for r in self.retrievers:
            for rank, (doc, _) in enumerate(r.search(query, self.depth), start=1):
                fused[doc] = fused.get(doc, 0.0) + 1.0 / (self.k_rrf + rank)
        # Ties go to the lower doc index, matching _top_k
        ranked = sorted(fused.items(), key=lambda x: (-x[1], x[0]))
        return ranked[:k]


class SentenceEncoder:
    """Thin wrapper around a sentence-transformers model that returns L2-normalised float32 vectors"""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", device: str | None = None):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name, device=device)
        self.name = model_name.split("/")[-1]

    @property
    def max_seq_length(self) -> int:
        return self.model.max_seq_length

    def num_tokens(self, texts: list[str]) -> list[int]:
        """Word-piece length of each text before truncation (to count truncated chunks)"""
        enc = self.model.tokenizer(texts, add_special_tokens=True, truncation=False)
        return [len(ids) for ids in enc["input_ids"]]

    def encode(self, texts: list[str], batch_size: int = 128) -> np.ndarray:
        emb = self.model.encode(
            texts, batch_size=batch_size, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return np.ascontiguousarray(emb, dtype=np.float32)
