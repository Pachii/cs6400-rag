"""Generate and cache canonicalized questions for a QASPER sample."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.propositions import OpenAICompatibleGenerator, api_key_from_environment  # noqa: E402
from ragsys.qasper import load_split  # noqa: E402
from ragsys.query_canonicalization import CodexCliCanonicalizer, canonicalize_questions  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--sample",
        default=ROOT / "data" / "samples" / "qasper_test_600_seed42.json",
        help="QASPER sample whose questions should be canonicalized",
    )
    ap.add_argument("--backend", choices=("api", "codex"), default="api")
    ap.add_argument("--base-url", help="OpenAI-compatible API base URL (required for --backend api)")
    ap.add_argument("--model", required=True, help="Model name accepted by the selected API")
    ap.add_argument("--out", default=None, help="JSONL cache path")
    ap.add_argument("--paper-id", default=None, help="canonicalize only questions about this paper")
    ap.add_argument("--max-questions", type=int, default=None, help="limit this run (useful for a resumable smoke test)")
    ap.add_argument("--timeout", type=float, default=300, help="per-question backend timeout in seconds")
    args = ap.parse_args()
    if args.backend == "api" and not args.base_url:
        ap.error("--base-url is required with --backend api")
    if args.backend == "codex" and args.base_url is not None:
        ap.error("--base-url is only supported with --backend api")
    if args.max_questions is not None and args.max_questions < 1:
        ap.error("--max-questions must be positive")
    if args.timeout <= 0:
        ap.error("--timeout must be positive")

    sample_path = Path(args.sample)
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    data = load_split(sample["split"])
    by_qid = data.by_qid()
    try:
        questions = [by_qid[item["qid"]] for item in sample["questions"]]
    except KeyError as exc:
        raise ValueError(f"sample contains a question id not found in QASPER: {exc.args[0]}") from exc
    if args.paper_id:
        questions = [question for question in questions if question.paper_id == args.paper_id]
        if not questions:
            raise ValueError(f"paper id {args.paper_id!r} has no questions in sample {sample_path}")
    if args.max_questions is not None:
        questions = questions[: args.max_questions]
    paper_ids = {question.paper_id for question in questions}
    papers = {paper_id: data.papers[paper_id] for paper_id in paper_ids}

    safe_model = re.sub(r"[^A-Za-z0-9._-]+", "-", args.model).strip("-") or "model"
    cache_name = f"{sample_path.stem}.{safe_model}.jsonl"
    if args.paper_id:
        cache_name = f"{sample_path.stem}.{args.paper_id}.{safe_model}.jsonl"
    cache_path = Path(args.out) if args.out else ROOT / "data" / "query_canonicalizations" / cache_name
    if args.backend == "codex":
        canonicalizer = CodexCliCanonicalizer(model=args.model, timeout=args.timeout)
        backend = "Codex CLI"
    else:
        canonicalizer = OpenAICompatibleGenerator(
            base_url=args.base_url,
            model=args.model,
            api_key=api_key_from_environment(),
            timeout=args.timeout,
        )
        backend = canonicalizer.url
    print(f"Canonicalizing {len(questions)} questions using model {args.model!r} via {backend}.")
    print(f"Persistent cache: {cache_path}")
    stats = canonicalize_questions(questions, papers, canonicalizer, args.model, cache_path)
    print(
        f"questions: {stats['questions_total']} total, {stats['cache_hits']} cached, "
        f"{stats['generated']} generated"
    )


if __name__ == "__main__":
    main()
