import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ragsys.metrics import hit_at_k, ndcg_at_k, precision_at_k, question_metrics, recall_at_k, reciprocal_rank
from ragsys.retrievers import BM25, HybridRRF
from ragsys.text import tokenize

DOCS = [
    "The model is trained on the AntiScam dataset of 220 dialogs.",
    "We evaluate perplexity and BLEU on held-out dialogs.",
    "Annotators labelled intents; inter-annotator kappa was 0.874.",
    "Dialogs dialogs dialogs about scams and persuasion.",
]


def brute_force_bm25(docs, query, k1=1.2, b=0.75):
    toks = [tokenize(d) for d in docs]
    n, avgdl = len(docs), sum(map(len, toks)) / len(docs)
    out = []
    for t in toks:
        tf, s = Counter(t), 0.0
        for term in tokenize(query):
            df = sum(term in d for d in toks)
            if df == 0:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            s += idf * tf[term] * (k1 + 1) / (tf[term] + k1 * (1 - b + b * len(t) / avgdl))
        out.append(s)
    return np.array(out)


def test_tokenize_stems_and_drops_stopwords():
    assert tokenize("The Dialogs were TRAINED, and evaluated!") == ["dialog", "were", "train", "evalu"]


def test_bm25_matches_formula():
    bm = BM25()
    bm.index(DOCS)
    for q in ["dialogs about scams", "annotator kappa", "BLEU perplexity dialogs", "unseen words only"]:
        assert np.allclose(bm.scores(q), brute_force_bm25(DOCS, q), atol=1e-5)


def test_bm25_ranking_and_ties():
    bm = BM25()
    bm.index(DOCS)
    assert bm.search("inter-annotator kappa", 1)[0][0] == 2
    # No matching terms: all scores tie at 0 and order falls back to doc index
    assert [i for i, _ in bm.search("zebra", 3)] == [0, 1, 2]


def test_metrics():
    ranked, gold = [5, 2, 9, 1], frozenset({2, 1, 7})
    assert recall_at_k(ranked, gold, 2) == 1 / 3
    assert recall_at_k(ranked, gold, 4) == 2 / 3
    assert hit_at_k(ranked, gold, 1) == 0.0 and hit_at_k(ranked, gold, 2) == 1.0
    assert precision_at_k(ranked, gold, 4) == 0.5
    assert reciprocal_rank(ranked, gold) == 0.5
    ideal = 1 + 1 / math.log2(3) + 1 / math.log2(4)
    assert math.isclose(ndcg_at_k(ranked, gold, 4), (1 / math.log2(3) + 1 / math.log2(5)) / ideal)


def test_question_metrics_max_over_annotators():
    m = question_metrics([3, 4, 5], [frozenset({9}), frozenset({4})], [1, 2])
    assert m["MRR"] == 0.5 and m["Hit@1"] == 0.0 and m["R@2"] == 1.0


class FixedRanking:
    def __init__(self, ranking):
        self.ranking, self.name = ranking, "fixed"

    def index(self, docs):
        pass

    def search(self, query, k):
        return [(d, 0.0) for d in self.ranking[:k]]


def test_rrf_fuses_ranks():
    rrf = HybridRRF([FixedRanking([0, 1, 2]), FixedRanking([2, 3, 0])], k_rrf=60, depth=3)
    ranked = rrf.search("q", 4)
    scores = dict(ranked)
    assert math.isclose(scores[0], 1 / 61 + 1 / 63)
    assert math.isclose(scores[2], 1 / 63 + 1 / 61)
    assert math.isclose(scores[1], 1 / 62)
    # 0 and 2 tie on fused score; lower doc index wins. 1 and 3 tie at 1/62 likewise.
    assert [d for d, _ in ranked] == [0, 2, 1, 3]


def test_rrf_depth_limits_contributions():
    rrf = HybridRRF([FixedRanking([0, 1, 2]), FixedRanking([2, 1, 0])], depth=1)
    assert [d for d, _ in rrf.search("q", 5)] == [0, 2]
