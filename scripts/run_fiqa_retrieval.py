"""Evaluate the QASPER baseline retrievers on FiQA's full shared corpus.

The runner mirrors run_qasper_retrieval.py: fixed sample, identical retriever
parameters, per-query run files, metrics, normal-approximation CIs, paired
differences, and dense truncation counts. Only the corpus/label wiring differs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.fiqa import DATA_DIR, Fiqa, Question, load_split  # noqa: E402
from ragsys.metrics import mean_ci, question_metrics  # noqa: E402
from scripts.run_qasper_retrieval import TABLE_METRICS, build_retriever  # noqa: E402


def run_method(retriever, questions: list[Question], data: Fiqa, depth: int, query_by_qid=None):
    """Index the entire corpus once, including documents without positive qrels."""
    started = time.perf_counter()
    retriever.index(data.texts)
    indexed = time.perf_counter()
    rankings = {}
    for question in questions:
        query = query_by_qid[question.qid] if query_by_qid is not None else question.question
        rankings[question.qid] = retriever.search(query, depth)
    searched = time.perf_counter()
    return rankings, {
        "index_s_total": indexed - started,
        "search_ms_per_query": 1000 * (searched - indexed) / len(questions),
    }


def render_markdown(summary: dict) -> str:
    lines = [
        f"FiQA {summary['split']}: {summary['n_evaluated']} queries, "
        f"{summary['n_documents']} original documents. Mean ± normal-approximation 95% CI.",
        "", "All queries search the full corpus. Metrics use original document IDs and binary relevance.",
        "", "| Method | " + " | ".join(TABLE_METRICS) + " | Search ms/q |",
        "|---|" + "---|" * (len(TABLE_METRICS) + 1),
    ]
    for result in summary["methods"].values():
        metrics = result["results"]["all"]
        cells = [f"{metrics[m][0]:.3f} ± {metrics[m][1]:.3f}" for m in TABLE_METRICS]
        lines.append(f"| {result['name']} | " + " | ".join(cells) + f" | {result['search_ms_per_query']:.2f} |")
    if summary["paired"]:
        lines += ["", "Paired differences (later method minus earlier; same queries; normal-approximation 95% CI):",
                  "", "| Comparison | " + " | ".join(TABLE_METRICS) + " |",
                  "|---|" + "---|" * len(TABLE_METRICS)]
        for comparison, differences in summary["paired"].items():
            lines.append(f"| {comparison} | " + " | ".join(
                f"{differences[m][0]:+.3f} ± {differences[m][1]:.3f}" for m in TABLE_METRICS) + " |")
    if "dense_truncation" in summary:
        t = summary["dense_truncation"]
        lines += ["", f"Dense encoder truncates at {t['max_seq_length']} word pieces: "
                  f"{t['documents_truncated']}/{t['documents_total']} documents affected."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", default=ROOT / "data" / "samples" / "fiqa_test_648_seed42.json")
    ap.add_argument("--methods", nargs="+", default=["bm25", "dense", "hybrid"])
    ap.add_argument("--ks", nargs="+", type=int, default=[1, 3, 5, 10])
    ap.add_argument("--depth", type=int, default=100)
    ap.add_argument("--out-dir", default=ROOT / "results" / "fiqa")
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = ap.parse_args()
    if args.depth < max(args.ks) or min(args.ks) < 1 or not {1, 5, 10}.issubset(args.ks):
        ap.error("--ks must include 1, 5, 10, be positive, and not exceed --depth")
    if len(set(args.methods)) != len(args.methods):
        ap.error("--methods must not contain duplicates")
    sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    data = load_split(sample["split"], args.data_dir)
    by_qid = data.by_qid()
    ids = [item["qid"] for item in sample["questions"]]
    if len(ids) != len(set(ids)):
        raise ValueError("sample contains duplicate question IDs")
    if set(ids) - by_qid.keys():
        raise ValueError("sample contains questions outside the selected FiQA split")
    sampled = [by_qid[qid] for qid in ids]
    questions = [question for question in sampled if question.has_text_evidence]
    if not questions:
        raise ValueError("no sampled queries have positive relevance judgments")
    document_ids = data.document_ids
    positions = {did: position for position, did in enumerate(document_ids)}
    output = Path(args.out_dir)
    output.mkdir(parents=True, exist_ok=True)
    encoders: dict = {}
    all_per_q = {}
    summary = {
        "split": sample["split"], "sample": Path(args.sample).name,
        "n_sampled": len(sampled), "n_evaluated": len(questions),
        "n_documents": len(data.documents), "diagnostics": dict(data.diagnostics),
        "retrieval_unit": "original document", "corpus_scope": "full corpus",
        "ks": args.ks, "depth": args.depth, "ci_method": "normal approximation (same as QASPER)",
        "methods": {},
    }
    print(f"{sample['split']}: {len(questions)} queries; {len(data.documents)} documents (full corpus)")
    for method in args.methods:
        retriever = build_retriever(method, encoders)
        rankings, timing = run_method(retriever, questions, data, args.depth)
        # A singleton gold set reuses the metric functions without maximizing over annotators.
        per_q = {q.qid: question_metrics(
            [position for position, _ in rankings[q.qid]],
            [frozenset(positions[did] for did in q.relevant_ids)], args.ks,
        ) for q in questions}
        with (output / f"{method}.run.jsonl").open("w", encoding="utf-8") as stream:
            for q in questions:
                stream.write(json.dumps({
                    "qid": q.qid, "question": q.question, "gold_sets": [sorted(q.relevant_ids)],
                    "ranked": [{"document_id": document_ids[position], "score": round(score, 4)}
                               for position, score in rankings[q.qid]],
                    "metrics": per_q[q.qid],
                }) + "\n")
        all_per_q[method] = per_q
        result = {"n": len(questions), **{
            metric: mean_ci([per_q[q.qid][metric] for q in questions])
            for metric in per_q[questions[0].qid]
        }}
        summary["methods"][method] = {"name": retriever.name, **timing, "results": {"all": result}}
        print(f"  {method}: " + "  ".join(f"{m}={result[m][0]:.3f}" for m in TABLE_METRICS))
    summary["paired"] = {
        f"{b} - {a}": {m: mean_ci([all_per_q[b][q.qid][m] - all_per_q[a][q.qid][m] for q in questions])
                         for m in TABLE_METRICS}
        for i, a in enumerate(args.methods) for b in args.methods[i + 1:]
    }
    if "minilm" in encoders:
        encoder = encoders["minilm"]
        lengths = encoder.num_tokens(data.texts)
        summary["dense_truncation"] = {
            "max_seq_length": encoder.max_seq_length,
            "documents_truncated": sum(n > encoder.max_seq_length for n in lengths),
            "documents_total": len(lengths),
        }
    (output / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    (output / "summary.md").write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
