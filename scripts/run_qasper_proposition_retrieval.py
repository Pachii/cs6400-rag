"""Compare original-paragraph and proposition retrieval on the same QASPER questions."""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.metrics import mean_ci, question_metrics  # noqa: E402
from ragsys.proposition_retrieval import PropositionCorpus, search_paragraphs  # noqa: E402
from ragsys.propositions import load_propositions_for_papers  # noqa: E402
from ragsys.qasper import ANSWER_TYPES, Question, load_split  # noqa: E402
from ragsys.query_canonicalization import load_canonical_questions  # noqa: E402
from ragsys.retrievers import HybridRRF, Retriever  # noqa: E402
from scripts.run_qasper_retrieval import DEFAULT_RRF_K, TABLE_METRICS, build_retriever, run_method  # noqa: E402


def build_proposition_retriever(method: str, encoder_cache: dict, depth: int) -> Retriever:
    if method == "hybrid":
        k_rrf = DEFAULT_RRF_K
    elif re.fullmatch(r"hybrid-k\d+", method):
        k_rrf = int(method.removeprefix("hybrid-k"))
    else:
        return build_retriever(method, encoder_cache)
    return HybridRRF(
        [build_retriever("bm25", encoder_cache), build_retriever("dense", encoder_cache)],
        k_rrf=k_rrf,
        depth=depth,
    )


def run_proposition_method(
    method: str,
    questions: list[Question],
    papers: dict,
    propositions: dict[tuple[str, int], list[str]],
    encoder_cache: dict,
    depth: int,
    query_by_qid: dict[str, str] | None = None,
) -> tuple[dict[str, list[tuple[int, float]]], dict[str, float]]:
    by_paper: dict[str, list[Question]] = defaultdict(list)
    for question in questions:
        by_paper[question.paper_id].append(question)

    rankings: dict[str, list[tuple[int, float]]] = {}
    index_s = search_s = 0.0
    for paper_id, paper_questions in by_paper.items():
        corpus = PropositionCorpus.from_paper(papers[paper_id], propositions)
        retriever = build_proposition_retriever(method, encoder_cache, len(corpus.texts))
        started = time.perf_counter()
        retriever.index(corpus.texts)
        indexed = time.perf_counter()
        for question in paper_questions:
            query = query_by_qid[question.qid] if query_by_qid is not None else question.question
            rankings[question.qid] = search_paragraphs(retriever, corpus, query, depth)
        searched = time.perf_counter()
        index_s += indexed - started
        search_s += searched - indexed
    return rankings, {
        "index_s_total": index_s,
        "search_ms_per_query": 1000 * search_s / len(questions),
    }


def _summarize(per_question: dict[str, dict[str, float]], questions: list[Question]) -> dict:
    def aggregate(group: list[Question]) -> dict:
        return {
            "n": len(group),
            **{
                metric: mean_ci([per_question[q.qid][metric] for q in group])
                for metric in per_question[group[0].qid]
            },
        }

    summary = {"all": aggregate(questions)}
    for answer_type in ANSWER_TYPES:
        group = [q for q in questions if q.answer_type == answer_type]
        if group:
            summary[answer_type] = aggregate(group)
    return summary


def _write_run(
    path: Path,
    questions: list[Question],
    papers: dict,
    rankings: dict[str, list[tuple[int, float]]],
    per_question: dict[str, dict[str, float]],
    query_by_qid: dict[str, str] | None = None,
) -> None:
    with path.open("w", encoding="utf-8") as file:
        for question in questions:
            paper = papers[question.paper_id]
            file.write(
                json.dumps(
                    {
                        "qid": question.qid,
                        "paper_id": question.paper_id,
                        "question": question.question,
                        "retrieval_query": (
                            query_by_qid[question.qid] if query_by_qid is not None else question.question
                        ),
                        "answer_type": question.answer_type,
                        "gold_sets": [sorted(gold) for gold in question.gold_sets],
                        "ranked": [
                            {
                                "pid": pid,
                                "score": round(score, 4),
                                "section": paper.paragraphs[pid].section,
                            }
                            for pid, score in rankings[question.qid]
                        ],
                        "metrics": per_question[question.qid],
                    }
                )
                + "\n"
            )


def _render_markdown(summary: dict) -> str:
    lines = [
        (
            f"QASPER {summary['split']}: proposition-vs-paragraph retrieval"
            + (" with original and canonicalized questions, " if summary["query_canonicalization"] else ", ")
            + f"{summary['n_evaluated']} questions with text evidence "
            + f"(of {summary['n_sampled']} sampled), {summary['n_papers']} papers, "
            + f"{summary['n_paragraphs']} source paragraphs, {summary['n_propositions']} propositions."
        ),
        "All results use the same questions and paragraph-level QASPER evidence labels. Mean ± 95% CI.",
        "",
        "| Method | " + " | ".join(TABLE_METRICS) + " | Search ms/q |",
        "|---|" + "---|" * (len(TABLE_METRICS) + 1),
    ]
    for method, result in summary["methods"].items():
        metrics = result["results"]["all"]
        cells = [f"{metrics[key][0]:.3f} ± {metrics[key][1]:.3f}" for key in TABLE_METRICS]
        lines.append(f"| {method} | " + " | ".join(cells) + f" | {result['search_ms_per_query']:.2f} |")

    if summary["paired_differences"]:
        lines += [
            "",
            "Paired differences on the same questions "
            "(intervals excluding 0 indicate a difference under this normal-approximation CI):",
            "",
            "| Comparison | " + " | ".join(TABLE_METRICS) + " |",
            "|---|" + "---|" * len(TABLE_METRICS),
        ]
    for comparison, differences in summary["paired_differences"].items():
        cells = [f"{differences[key][0]:+.3f} ± {differences[key][1]:.3f}" for key in TABLE_METRICS]
        lines.append(f"| {comparison} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", default=ROOT / "data" / "samples" / "qasper_test_600_seed42.json")
    ap.add_argument("--cache", required=True, help="complete proposition JSONL cache")
    ap.add_argument("--model", required=True, help="model identifier used to generate the cache")
    ap.add_argument("--paper-id", default=None, help="restrict evaluation to one paper for a smoke test")
    ap.add_argument("--query-cache", default=None, help="canonical-query JSONL cache; enables query rewrite ablations")
    ap.add_argument("--query-model", default=None, help="model identifier used to generate the query cache")
    ap.add_argument("--methods", nargs="+", default=["bm25", "dense", "hybrid"])
    ap.add_argument("--ks", nargs="+", type=int, default=[1, 3, 5, 10])
    ap.add_argument("--depth", type=int, default=100, help="number of unique paragraphs to rank")
    ap.add_argument("--out-dir", default=ROOT / "results" / "qasper_propositions")
    args = ap.parse_args()
    if args.depth < 1 or any(k < 1 for k in args.ks):
        ap.error("--depth and every --ks value must be positive")
    if not {1, 5, 10}.issubset(args.ks):
        ap.error("--ks must include 1, 5, and 10 because these are reported in the comparison table")
    if bool(args.query_cache) != bool(args.query_model):
        ap.error("--query-cache and --query-model must be supplied together")

    sample_path = Path(args.sample)
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    data = load_split(sample["split"])
    by_qid = data.by_qid()
    try:
        sampled = [by_qid[item["qid"]] for item in sample["questions"]]
    except KeyError as exc:
        raise ValueError(f"sample contains a question id not found in QASPER: {exc.args[0]}") from exc
    if args.paper_id:
        sampled = [question for question in sampled if question.paper_id == args.paper_id]
        if not sampled:
            raise ValueError(f"paper id {args.paper_id!r} has no questions in sample {sample_path}")
    questions = [question for question in sampled if question.has_text_evidence]
    if not questions:
        raise ValueError("the selected sample/paper has no questions with text evidence to evaluate")
    papers_used = sorted({question.paper_id for question in questions})
    papers = {paper_id: data.papers[paper_id] for paper_id in papers_used}
    propositions = load_propositions_for_papers(Path(args.cache), list(papers.values()), args.model)
    canonical_queries = (
        load_canonical_questions(Path(args.query_cache), questions, papers, args.query_model)
        if args.query_cache
        else None
    )
    n_paragraphs = sum(len(paper.paragraphs) for paper in papers.values())
    n_propositions = sum(len(values) for values in propositions.values())
    print(
        f"{sample['split']}: {len(sampled)} sampled, {len(questions)} with text evidence, "
        f"{len(papers)} papers, {n_paragraphs} fully covered paragraphs, {n_propositions} propositions"
    )

    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    encoders: dict = {}
    summary = {
        "split": sample["split"],
        "sample": sample_path.name,
        "cache": str(Path(args.cache)),
        "model": args.model,
        "query_cache": str(Path(args.query_cache)) if args.query_cache else None,
        "query_model": args.query_model,
        "query_canonicalization": canonical_queries is not None,
        "paper_id": args.paper_id,
        "n_sampled": len(sampled),
        "n_evaluated": len(questions),
        "n_papers": len(papers),
        "n_paragraphs": n_paragraphs,
        "n_propositions": n_propositions,
        "methods": {},
        "paired_differences": {},
    }
    for method in args.methods:
        baseline_name = f"paragraph-original-{method}"
        proposition_name = f"proposition-original-{method}"
        baseline_retriever = build_retriever(method, encoders)
        baseline_rankings, baseline_timing = run_method(baseline_retriever, questions, data.papers, args.depth)
        proposition_rankings, proposition_timing = run_proposition_method(
            method, questions, data.papers, propositions, encoders, args.depth
        )
        experiments = [
            (baseline_name, baseline_retriever.name, baseline_rankings, baseline_timing),
            (proposition_name, f"{method} over propositions", proposition_rankings, proposition_timing),
        ]
        if canonical_queries is not None:
            canonical_baseline_name = f"paragraph-canonical-{method}"
            canonical_proposition_name = f"proposition-canonical-{method}"
            canonical_baseline_retriever = build_retriever(method, encoders)
            canonical_baseline_rankings, canonical_baseline_timing = run_method(
                canonical_baseline_retriever,
                questions,
                data.papers,
                args.depth,
                canonical_queries,
            )
            canonical_proposition_rankings, canonical_proposition_timing = run_proposition_method(
                method,
                questions,
                data.papers,
                propositions,
                encoders,
                args.depth,
                canonical_queries,
            )
            experiments.extend(
                [
                    (
                        canonical_baseline_name,
                        f"{canonical_baseline_retriever.name} with canonical queries",
                        canonical_baseline_rankings,
                        canonical_baseline_timing,
                    ),
                    (
                        canonical_proposition_name,
                        f"{method} over propositions with canonical queries",
                        canonical_proposition_rankings,
                        canonical_proposition_timing,
                    ),
                ]
            )

        per_method_metrics = {}
        for experiment_name, display_name, rankings, timing in experiments:
            metrics = {
                question.qid: question_metrics(
                    [pid for pid, _ in rankings[question.qid]], question.gold_sets, args.ks
                )
                for question in questions
            }
            per_method_metrics[experiment_name] = metrics
            summary["methods"][experiment_name] = {
                "name": display_name,
                **timing,
                "results": _summarize(metrics, questions),
            }
            _write_run(
                output_dir / f"{experiment_name}.run.jsonl",
                questions,
                data.papers,
                rankings,
                metrics,
                canonical_queries if experiment_name.endswith(f"canonical-{method}") else None,
            )

        comparison_pairs = [
            (proposition_name, baseline_name),
        ]
        if canonical_queries is not None:
            comparison_pairs.extend(
                [
                    (canonical_baseline_name, baseline_name),
                    (canonical_proposition_name, proposition_name),
                    (canonical_proposition_name, canonical_baseline_name),
                    # both changes together against the plain baseline
                    (canonical_proposition_name, baseline_name),
                ]
            )
        for higher, lower in comparison_pairs:
            comparison_name = f"{higher} - {lower}"
            summary["paired_differences"][comparison_name] = {
                metric: mean_ci(
                    [
                        per_method_metrics[higher][question.qid][metric]
                        - per_method_metrics[lower][question.qid][metric]
                        for question in questions
                    ]
                )
                for metric in TABLE_METRICS
            }
        print(
            f"completed {method}: paragraph/proposition retrieval"
            + (" with original and canonical questions" if canonical_queries is not None else "")
        )

    (output_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    (output_dir / "summary.md").write_text(_render_markdown(summary), encoding="utf-8")
    print(f"wrote {output_dir}")


if __name__ == "__main__":
    main()
