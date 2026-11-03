"""Paragraph-level retrieval metrics with binary relevance.

QASPER has several annotators per question, each with their own evidence set.
Following the official evaluator (which takes the max Evidence F1 over
annotators), each metric is computed against every annotator's gold set and the
best value is kept, independently per metric.
"""
from __future__ import annotations

import math


def recall_at_k(ranked: list[int], gold: frozenset[int], k: int) -> float:
    """Fraction of gold paragraphs that appear in the top k."""
    return len(gold.intersection(ranked[:k])) / len(gold)


def hit_at_k(ranked: list[int], gold: frozenset[int], k: int) -> float:
    """1 if at least one gold paragraph appears in the top k."""
    return float(any(r in gold for r in ranked[:k]))


def precision_at_k(ranked: list[int], gold: frozenset[int], k: int) -> float:
    """Gold paragraphs in the top k, divided by k (not by the number retrieved)."""
    return len(gold.intersection(ranked[:k])) / k


def reciprocal_rank(ranked: list[int], gold: frozenset[int]) -> float:
    """1 / rank of the first gold paragraph; 0 if none was retrieved."""
    for rank, r in enumerate(ranked, start=1):
        if r in gold:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(ranked: list[int], gold: frozenset[int], k: int) -> float:
    dcg = sum(1.0 / math.log2(rank + 1) for rank, r in enumerate(ranked[:k], start=1) if r in gold)
    ideal = sum(1.0 / math.log2(rank + 1) for rank in range(1, min(len(gold), k) + 1))
    return dcg / ideal


def question_metrics(ranked: list[int], gold_sets: list[frozenset[int]], ks: list[int]) -> dict[str, float]:
    """All metrics for one question, each maxed over annotators."""
    fns = {"MRR": lambda g: reciprocal_rank(ranked, g)}
    for k in ks:
        fns[f"R@{k}"] = lambda g, k=k: recall_at_k(ranked, g, k)
        fns[f"Hit@{k}"] = lambda g, k=k: hit_at_k(ranked, g, k)
        fns[f"P@{k}"] = lambda g, k=k: precision_at_k(ranked, g, k)
        fns[f"nDCG@{k}"] = lambda g, k=k: ndcg_at_k(ranked, g, k)
    return {name: max(fn(g) for g in gold_sets) for name, fn in fns.items()}


def mean_ci(values: list[float]) -> tuple[float, float]:
    """Mean and half-width of a normal-approximation 95% confidence interval."""
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return mean, 0.0
    var = sum((v - mean) ** 2 for v in values) / (n - 1)
    return mean, 1.96 * math.sqrt(var / n)
