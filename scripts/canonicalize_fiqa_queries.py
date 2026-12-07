"""Canonicalize FiQA questions with the same prompt and cache format as QASPER."""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.fiqa import load_split  # noqa: E402
from ragsys.propositions import OpenAICompatibleGenerator, api_key_from_environment  # noqa: E402
from ragsys.query_canonicalization import (  # noqa: E402
    QUERY_PROMPT_VERSION, CodexCliCanonicalizer, _input_hash, canonicalize_questions, load_query_cache,
)

COLLECTION_ID = "fiqa"
COLLECTION_TITLE = "FiQA"


@dataclass
class CacheQuestion:
    """What the query cache needs per question. paper_id is just "fiqa"."""
    qid: str
    paper_id: str
    question: str


@dataclass
class CachePaper:
    title: str


def cache_inputs(questions) -> tuple[list[CacheQuestion], dict[str, CachePaper]]:
    """Wrap FiQA questions so the QASPER canonicalization code accepts them."""
    return (
        [CacheQuestion(q.qid, COLLECTION_ID, q.question) for q in questions],
        {COLLECTION_ID: CachePaper(COLLECTION_TITLE)},
    )


def default_cache_path(split: str, model: str) -> Path:
    safe_model = re.sub(r"[^A-Za-z0-9._-]+", "-", model).strip("-") or "model"
    return ROOT / "data" / "query_canonicalizations" / f"fiqa_{split}.{safe_model}.jsonl"


class Precomputed:
    """Canonicalizes all questions in parallel up front, then hands the results to the cache writer."""

    def __init__(self, canonicalizer, workers: int, attempts: int = 3):
        self.canonicalizer, self.workers, self.attempts = canonicalizer, workers, attempts
        self.results: dict[str, str] = {}

    def run(self, questions: list[str]) -> None:
        def one(question: str) -> None:
            error = None
            for _ in range(self.attempts):
                try:
                    self.results[question] = self.canonicalizer.canonicalize_question(COLLECTION_TITLE, question)
                    return
                except (RuntimeError, ValueError) as exc:  # a failed or malformed call; try again
                    error = exc
            raise RuntimeError(f"canonicalization failed {self.attempts} times: {error}")

        with ThreadPoolExecutor(self.workers) as pool:
            list(pool.map(one, sorted(set(questions))))

    def canonicalize_question(self, title: str, question: str) -> str:
        return self.results[question]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", default=ROOT / "data" / "samples" / "fiqa_test_648_seed42.json")
    ap.add_argument("--backend", choices=("api", "codex"), default="api")
    ap.add_argument("--base-url", help="OpenAI-compatible API base URL (required for --backend api)")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default=None, help="JSONL cache path")
    ap.add_argument("--max-questions", type=int, default=None, help="limit this run (useful for a smoke test)")
    ap.add_argument("--timeout", type=float, default=300, help="per-question backend timeout in seconds")
    ap.add_argument("--workers", type=int, default=8, help="questions canonicalized at the same time")
    args = ap.parse_args()
    if args.backend == "api" and not args.base_url:
        ap.error("--base-url is required with --backend api")
    if args.backend == "codex" and args.base_url is not None:
        ap.error("--base-url is only supported with --backend api")

    sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    split = sample["split"]
    by_qid = load_split(split).by_qid()
    questions = [by_qid[item["qid"]] for item in sample["questions"]]
    questions = [q for q in questions if q.has_text_evidence]
    if args.max_questions is not None:
        questions = questions[: args.max_questions]
    cache_questions, papers = cache_inputs(questions)
    cache_path = Path(args.out) if args.out else default_cache_path(split, args.model)
    if args.backend == "codex":
        canonicalizer = CodexCliCanonicalizer(model=args.model, timeout=args.timeout)
    else:
        canonicalizer = OpenAICompatibleGenerator(
            base_url=args.base_url, model=args.model, api_key=api_key_from_environment(), timeout=args.timeout
        )
    cached = load_query_cache(cache_path)
    missing = [
        q.question for q in cache_questions
        if (q.qid, _input_hash(COLLECTION_TITLE, q.question), args.model, QUERY_PROMPT_VERSION) not in cached
    ]
    print(f"Canonicalizing {len(missing)} of {len(questions)} FiQA {split} questions with {args.model!r}.")
    print(f"Persistent cache: {cache_path}")
    precomputed = Precomputed(canonicalizer, args.workers)
    precomputed.run(missing)
    stats = canonicalize_questions(cache_questions, papers, precomputed, args.model, cache_path)
    print(f"questions: {stats['questions_total']} total, {stats['cache_hits']} cached, {stats['generated']} generated")


if __name__ == "__main__":
    main()
