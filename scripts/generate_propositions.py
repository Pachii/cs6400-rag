"""Generate and cache propositions for the papers referenced by a QASPER sample."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.propositions import (  # noqa: E402
    CodexCliGenerator,
    OpenAICompatibleGenerator,
    api_key_from_environment,
    generate_for_papers,
)
from ragsys.qasper import load_split  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--sample",
        default=ROOT / "data" / "samples" / "qasper_test_600_seed42.json",
        help="QASPER sample; all paragraphs from its referenced papers are processed",
    )
    ap.add_argument("--backend", choices=("api", "codex"), default="api", help="Generation backend (default: api)")
    ap.add_argument("--base-url", help="Required for the API backend, e.g. http://localhost:11434/v1")
    ap.add_argument("--model", required=True, help="Model name accepted by the selected backend")
    ap.add_argument("--out", default=None, help="JSONL cache path")
    ap.add_argument(
        "--paper-id",
        default=None,
        help="process only this paper ID (it must be referenced by the selected sample)",
    )
    ap.add_argument(
        "--max-new-paragraphs",
        type=int,
        default=None,
        help="generate at most this many uncached paragraphs (useful for a small test run)",
    )
    args = ap.parse_args()
    if args.backend == "api" and not args.base_url:
        ap.error("--base-url is required with --backend api")
    if args.backend == "codex" and args.base_url is not None:
        ap.error("--base-url is only supported with --backend api")

    sample_path = Path(args.sample)
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    split = sample["split"]
    data = load_split(split)
    questions_by_id = data.by_qid()
    try:
        paper_ids = {questions_by_id[item["qid"]].paper_id for item in sample["questions"]}
    except KeyError as exc:
        raise ValueError(f"sample contains a question id not found in QASPER {split}: {exc.args[0]}") from exc
    if args.paper_id and args.paper_id not in paper_ids:
        raise ValueError(f"paper id {args.paper_id!r} is not referenced by sample {sample_path}")
    selected_paper_ids = [args.paper_id] if args.paper_id else sorted(paper_ids)
    papers = [data.papers[paper_id] for paper_id in selected_paper_ids]

    safe_model = re.sub(r"[^A-Za-z0-9._-]+", "-", args.model).strip("-") or "model"
    output_path = Path(args.out) if args.out else ROOT / "data" / "propositions" / f"{sample_path.stem}.{safe_model}.jsonl"
    if args.backend == "codex":
        generator = CodexCliGenerator(model=args.model)
        backend = "Codex CLI"
    else:
        generator = OpenAICompatibleGenerator(
            base_url=args.base_url,
            model=args.model,
            api_key=api_key_from_environment(),
        )
        backend = generator.url
    print(f"Generating propositions for {len(papers)} papers using model {args.model!r} via {backend}.")
    print(f"Persistent cache: {output_path}")
    stats = generate_for_papers(
        papers,
        generator,
        args.model,
        output_path,
        max_new_paragraphs=args.max_new_paragraphs,
    )
    print(
        f"paragraphs: {stats['paragraphs_total']} total, {stats['cache_hits']} cached, "
        f"{stats['generated']} generated, {stats['pending']} pending"
    )
    if stats["pending"]:
        print("Run the same command again to continue; completed paragraphs are cached.")


if __name__ == "__main__":
    main()
