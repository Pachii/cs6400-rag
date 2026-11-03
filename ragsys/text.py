"""
Shared tokenizer for every sparse index (baseline paragraphs and, later, propositions)
"""
from __future__ import annotations

import re
from functools import lru_cache

from nltk.stem import PorterStemmer

_TOKEN = re.compile(r"[a-z0-9]+")
_stemmer = PorterStemmer()

# Lucene / Pyserini default English stopword list
STOPWORDS = frozenset(
    "a an and are as at be but by for if in into is it no not of on or such that the "
    "their then there these they this to was will with".split()
)


@lru_cache(maxsize=500_000)
def _stem(word: str) -> str:
    return _stemmer.stem(word)


def tokenize(text: str, stem: bool = True, remove_stopwords: bool = True) -> list[str]:
    tokens = _TOKEN.findall(text.lower())
    if remove_stopwords:
        tokens = [t for t in tokens if t not in STOPWORDS]
    if stem:
        tokens = [_stem(t) for t in tokens]
    return tokens
