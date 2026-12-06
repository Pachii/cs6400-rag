"""Evaluate retrievers on QASPER at the paragraph level.

Setup: for each question, the candidates are the paragraphs of that question's
paper only (QASPER questions are paper-specific). Every method indexes the same
paragraph chunks from ragsys.qasper and is scored against the same gold sets.
Questions without text evidence (unanswerable, or figure/table-only evidence)
are excluded from retrieval metrics.

Outputs, per method, in --out-dir:
  <method>.run.jsonl   ranked paragraph ids + scores per question (provenance / later QA)
  summary.json         all metrics, overall and by answer type, with 95% CIs
  summary.md           the main table

    python scripts/run_qasper_retrieval.py --sample data/samples/qasper_test_600_seed42.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.metrics import mean_ci, question_metrics  # noqa: E402
from ragsys.qasper import ANSWER_TYPES, Question, load_split  # noqa: E402
from ragsys.retrievers import BM25, DenseRetriever, HybridRRF, Retriever, SentenceEncoder  # noqa: E402

TABLE_METRICS = ["R@1", "R@5", "R@10", "Hit@1", "Hit@5", "Hit@10", "MRR", "nDCG@10"]
DEFAULT_RRF_K = 60


def build_retriever(method: str, encoder_cache: dict) -> Retriever:
    """bm25 | dense | hybrid (RRF of the two, k=60) | hybrid-k<N> (RRF with k=N)"""
    if method == "bm25":
        return BM25()
    if method == "dense":
        if "minilm" not in encoder_cache:
            encoder_cache["minilm"] = SentenceEncoder("sentence-transformers/all-MiniLM-L6-v2")
        return DenseRetriever(encoder_cache["minilm"])
    if method == "hybrid" or method.startswith("hybrid-k"):
        k_rrf = int(method.removeprefix("hybrid-k")) if method != "hybrid" else DEFAULT_RRF_K
        return HybridRRF([build_retriever("bm25", encoder_cache), build_retriever("dense", encoder_cache)], k_rrf)
    raise ValueError(f"unknown method {method}")


def run_method(
    retriever: Retriever,
    questions: list[Question],
    papers,
    depth: int,
    query_by_qid: dict[str, str] | None = None,
):
    """Index each paper once, run its questions. Returns rankings and timing."""
    by_paper: dict[str, list[Question]] = defaultdict(list)
    for q in questions:
        by_paper[q.paper_id].append(q)

    rankings: dict[str, list[tuple[int, float]]] = {}
    index_s = search_s = 0.0
    for paper_id, qs in by_paper.items():
        t0 = time.perf_counter()
        retriever.index(papers[paper_id].texts)
        t1 = time.perf_counter()
        for q in qs:
            query = query_by_qid[q.qid] if query_by_qid is not None else q.question
            rankings[q.qid] = retriever.search(query, depth)
        t2 = time.perf_counter()
        index_s += t1 - t0
        search_s += t2 - t1
    return rankings, {"index_s_total": index_s, "search_ms_per_query": 1000 * search_s / len(questions)}


def summarize(per_q: dict[str, dict[str, float]], questions: list[Question]) -> dict:
    def agg(qs):
        names = per_q[qs[0].qid].keys()
        return {"n": len(qs), **{m: mean_ci([per_q[q.qid][m] for q in qs]) for m in names}}

    out = {"all": agg(questions)}
    for t in ANSWER_TYPES:
        qs = [q for q in questions if q.answer_type == t]
        if qs:
            out[t] = agg(qs)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default=ROOT / "data" / "samples" / "qasper_test_600_seed42.json")
    ap.add_argument("--methods", nargs="+", default=["bm25", "dense", "hybrid"])
    ap.add_argument("--ks", nargs="+", type=int, default=[1, 3, 5, 10])
    ap.add_argument("--depth", type=int, default=100, help="ranking depth saved to run files")
    ap.add_argument("--out-dir", default=ROOT / "results" / "qasper")
    args = ap.parse_args()

    sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    data = load_split(sample["split"])
    by_qid = data.by_qid()
    sampled = [by_qid[s["qid"]] for s in sample["questions"]]
    questions = [q for q in sampled if q.has_text_evidence]
    papers_used = {q.paper_id for q in questions}
    n_paras = [len(data.papers[p].paragraphs) for p in papers_used]
    print(
        f"{sample['split']}: {len(sampled)} sampled, {len(questions)} with text evidence, "
        f"{len(papers_used)} papers, {sum(n_paras)} paragraphs "
        f"(median {sorted(n_paras)[len(n_paras) // 2]}/paper)"
    )
    print(f"evidence strings dropped across the split: {dict(data.dropped)}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    encoders: dict = {}
    all_per_q: dict[str, dict[str, dict[str, float]]] = {}
    summary = {
        "split": sample["split"],
        "sample": str(Path(args.sample).name),
        "n_sampled": len(sampled),
        "n_evaluated": len(questions),
        "n_papers": len(papers_used),
        "n_paragraphs": sum(n_paras),
        "dropped_evidence_in_split": dict(data.dropped),
        "methods": {},
    }

    for method in args.methods:
        retriever = build_retriever(method, encoders)
        rankings, timing = run_method(retriever, questions, data.papers, args.depth)
        per_q = {
            q.qid: question_metrics([pid for pid, _ in rankings[q.qid]], q.gold_sets, args.ks) for q in questions
        }
        with open(out_dir / f"{method}.run.jsonl", "w", encoding="utf-8") as f:
            for q in questions:
                paper = data.papers[q.paper_id]
                f.write(
                    json.dumps(
                        {
                            "qid": q.qid,
                            "paper_id": q.paper_id,
                            "question": q.question,
                            "answer_type": q.answer_type,
                            "gold_sets": [sorted(g) for g in q.gold_sets],
                            "ranked": [
                                {"pid": pid, "score": round(score, 4), "section": paper.paragraphs[pid].section}
                                for pid, score in rankings[q.qid]
                            ],
                            "metrics": per_q[q.qid],
                        }
                    )
                    + "\n"
                )
        all_per_q[method] = per_q
        summary["methods"][method] = {"name": retriever.name, **timing, "results": summarize(per_q, questions)}
        res = summary["methods"][method]["results"]["all"]
        print(f"  {method:6s} " + "  ".join(f"{m}={res[m][0]:.3f}" for m in TABLE_METRICS)
              + f"  ({timing['search_ms_per_query']:.2f} ms/query)")

    # Paired differences (later method minus earlier) on the same questions; the right test for
    # "is method B better than A", since per-method CIs ignore the question-level pairing.
    summary["paired"] = {
        f"{b} - {a}": {
            m: mean_ci([all_per_q[b][q.qid][m] - all_per_q[a][q.qid][m] for q in questions])
            for m in TABLE_METRICS
        }
        for i, a in enumerate(args.methods)
        for b in args.methods[i + 1 :]
    }

    if "minilm" in encoders:
        enc = encoders["minilm"]
        lengths = enc.num_tokens([t for p in papers_used for t in data.papers[p].texts])
        summary["dense_truncation"] = {
            "max_seq_length": enc.max_seq_length,
            "paragraphs_truncated": sum(n > enc.max_seq_length for n in lengths),
            "paragraphs_total": len(lengths),
        }

    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    (out_dir / "summary.md").write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {out_dir}")


def render_markdown(summary: dict) -> str:
    lines = [
        f"QASPER {summary['split']}: {summary['n_evaluated']} questions with text evidence "
        f"(of {summary['n_sampled']} sampled), {summary['n_papers']} papers, "
        f"{summary['n_paragraphs']} paragraph chunks. Mean ± 95% CI.",
        "",
        "| Method | " + " | ".join(TABLE_METRICS) + " | Search ms/q |",
        "|---|" + "---|" * (len(TABLE_METRICS) + 1),
    ]
    for method, m in summary["methods"].items():
        res = m["results"]["all"]
        cells = [f"{res[k][0]:.3f} ± {res[k][1]:.3f}" for k in TABLE_METRICS]
        lines.append(f"| {m['name']} | " + " | ".join(cells) + f" | {m['search_ms_per_query']:.2f} |")

    if summary["paired"]:
        lines += ["", "Paired differences (same questions, mean ± 95% CI; "
                      "an interval that excludes 0 is a significant difference):", "",
                  "| Comparison | " + " | ".join(TABLE_METRICS) + " |", "|---|" + "---|" * len(TABLE_METRICS)]
        for pair, diffs in summary["paired"].items():
            cells = [f"{diffs[k][0]:+.3f} ± {diffs[k][1]:.3f}" for k in TABLE_METRICS]
            lines.append(f"| {pair} | " + " | ".join(cells) + " |")

    lines += ["", "Recall@5 by majority answer type (\"none\" = majority said unanswerable, but another annotator gave evidence):",
              "", "| Method | " + " | ".join(ANSWER_TYPES) + " |", "|---|" + "---|" * len(ANSWER_TYPES)]
    for method, m in summary["methods"].items():
        res = m["results"]
        cells = [f"{res[t]['R@5'][0]:.3f} (n={res[t]['n']})" if t in res else "-" for t in ANSWER_TYPES]
        lines.append(f"| {m['name']} | " + " | ".join(cells) + " |")
    if "dense_truncation" in summary:
        t = summary["dense_truncation"]
        lines += ["", f"Dense encoder truncates input at {t['max_seq_length']} word pieces: "
                      f"{t['paragraphs_truncated']}/{t['paragraphs_total']} paragraphs affected."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
