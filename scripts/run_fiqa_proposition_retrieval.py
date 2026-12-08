"""Compare passage and proposition retrieval on FiQA, with original and canonicalized questions."""
from __future__ import annotations

import argparse
import gzip
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ragsys.propositions as P  # noqa: E402
from ragsys.fiqa import load_split  # noqa: E402
from ragsys.metrics import mean_ci, question_metrics  # noqa: E402
from ragsys.query_canonicalization import load_canonical_questions  # noqa: E402
from ragsys.retrievers import HybridRRF  # noqa: E402
from scripts.canonicalize_fiqa_queries import cache_inputs  # noqa: E402
from scripts.run_qasper_retrieval import DEFAULT_RRF_K, TABLE_METRICS, build_retriever  # noqa: E402

METHODS = ("bm25", "dense", "hybrid")


def load_fiqa_propositions(path: Path, documents: dict, model: str) -> dict[str, list[str]]:
    """Load propositions for every non-empty passage (unpacks the .gz if needed) and check they match the corpus."""
    packed = path.with_name(path.name + ".gz")
    if not path.is_file() and packed.is_file():
        with gzip.open(packed, "rb") as source, path.open("wb") as out:
            shutil.copyfileobj(source, out)
    cache = P.load_proposition_cache(path)
    propositions: dict[str, list[str]] = {}
    missing = []
    for document in documents.values():
        if not document.text:
            continue
        key = (document.document_id, 0, P._generation_hash(document.title, "", document.text), model, P.PROMPT_VERSION)
        record = cache.get(key)
        if record is None:
            missing.append(document.document_id)
        else:
            propositions[document.document_id] = record["propositions"]
    if missing:
        raise ValueError(f"proposition cache {path} lacks {len(missing)} passages for model {model!r}, e.g. {missing[:5]}")
    return propositions


def search_parents(retriever, parent_of: list[int], query: str, depth: int, proposition_depth: int):
    """Search propositions and map the hits back to their passages, keeping each passage once."""
    ranked, seen = [], set()
    for proposition, score in retriever.search(query, proposition_depth):
        parent = parent_of[proposition]
        if parent not in seen:
            seen.add(parent)
            ranked.append((parent, score))
            if len(ranked) == depth:
                break
    return ranked


def render_markdown(summary: dict) -> str:
    lines = [
        f"FiQA {summary['split']}: proposition-vs-passage retrieval"
        + (" with original and canonicalized questions, " if summary["query_canonicalization"] else ", ")
        + f"{summary['n_evaluated']} questions, {summary['n_documents']} passages (full corpus), "
        + f"{summary['n_propositions']} propositions.",
        "All results use the same questions and passage-level binary relevance labels. Mean ± 95% CI.",
        "",
        "| Method | " + " | ".join(TABLE_METRICS) + " | Search ms/q |",
        "|---|" + "---|" * (len(TABLE_METRICS) + 1),
    ]
    for method, result in summary["methods"].items():
        metrics = result["results"]["all"]
        cells = [f"{metrics[key][0]:.3f} ± {metrics[key][1]:.3f}" for key in TABLE_METRICS]
        lines.append(f"| {method} | " + " | ".join(cells) + f" | {result['search_ms_per_query']:.2f} |")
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
    lines += [
        "",
        f"Proposition search depth: {summary['proposition_depth']} propositions per retriever; "
        f"ranking depth: {summary['depth']} passages. Dense encoder truncates at "
        f"{summary['dense_truncation']['max_seq_length']} word pieces: "
        f"{summary['dense_truncation']['documents_truncated']}/{summary['dense_truncation']['documents_total']} passages and "
        f"{summary['dense_truncation']['propositions_truncated']}/{summary['dense_truncation']['propositions_total']} "
        "propositions affected.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", default=ROOT / "data" / "samples" / "fiqa_test_648_seed42.json")
    ap.add_argument("--cache", default=None, help="proposition JSONL cache (default data/propositions/fiqa_corpus.<model>.jsonl)")
    ap.add_argument("--model", required=True, help="model identifier used to generate the proposition cache")
    ap.add_argument("--query-cache", default=None, help="canonical-query JSONL cache; enables query rewrite ablations")
    ap.add_argument("--query-model", default=None, help="model identifier used to generate the query cache")
    ap.add_argument("--methods", nargs="+", default=list(METHODS), choices=METHODS)
    ap.add_argument("--ks", nargs="+", type=int, default=[1, 3, 5, 10])
    ap.add_argument("--depth", type=int, default=100, help="number of unique passages to rank")
    ap.add_argument("--proposition-depth", type=int, default=1000, help="propositions taken from each retriever")
    ap.add_argument("--max-questions", type=int, default=None, help="evaluate only the first N questions (smoke test)")
    ap.add_argument("--out-dir", default=ROOT / "results" / "fiqa_propositions")
    args = ap.parse_args()
    if not {1, 5, 10}.issubset(args.ks) or args.depth < max(args.ks) or args.proposition_depth < args.depth:
        ap.error("--ks must include 1, 5, 10; --depth must cover them; --proposition-depth must be at least --depth")
    if any(k < 1 for k in args.ks) or (args.max_questions is not None and args.max_questions < 1):
        ap.error("cutoffs and --max-questions must be positive")
    if bool(args.query_cache) != bool(args.query_model):
        ap.error("--query-cache and --query-model must be supplied together")

    sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    split = sample["split"]
    data = load_split(split)
    by_qid = data.by_qid()
    questions = [by_qid[item["qid"]] for item in sample["questions"]]
    questions = [q for q in questions if q.has_text_evidence]
    if args.max_questions is not None:
        questions = questions[: args.max_questions]
    if not questions or len({q.qid for q in questions}) != len(questions):
        raise ValueError("sample must contain unique evaluable questions")
    document_ids = data.document_ids
    position = {document_id: i for i, document_id in enumerate(document_ids)}
    safe_model = "".join(c if c.isalnum() or c in "._-" else "-" for c in args.model).strip("-") or "model"
    version = "" if P.PROMPT_VERSION == "propositions-v1" else f".{P.PROMPT_VERSION}"
    cache_path = Path(args.cache) if args.cache else ROOT / "data" / "propositions" / f"fiqa_corpus.{safe_model}{version}.jsonl"
    propositions = load_fiqa_propositions(cache_path, data.documents, args.model)
    proposition_texts: list[str] = []
    parent_of: list[int] = []
    for document_id in document_ids:
        for text in propositions.get(document_id, ()):
            proposition_texts.append(text)
            parent_of.append(position[document_id])
    canonical = None
    if args.query_cache:
        cache_questions, papers = cache_inputs(questions)
        canonical = load_canonical_questions(Path(args.query_cache), cache_questions, papers, args.query_model)
    print(
        f"{split}: {len(questions)} questions, {len(document_ids)} passages, {len(proposition_texts)} propositions"
        + (", original and canonical questions" if canonical else ""), flush=True,
    )

    # Build each index once and share it across methods.
    encoders: dict = {}
    corpora = {"paragraph": data.texts, "proposition": proposition_texts}
    retrievers: dict[str, dict] = {}
    index_seconds: dict[str, dict[str, float]] = {}
    for corpus_name, texts in corpora.items():
        retrievers[corpus_name], index_seconds[corpus_name] = {}, {}
        components = ("bm25", "dense") if "hybrid" in args.methods else tuple(dict.fromkeys(args.methods))
        for method in components:
            retriever = build_retriever(method, encoders)
            started = time.perf_counter()
            retriever.index(texts)
            index_seconds[corpus_name][method] = time.perf_counter() - started
            retrievers[corpus_name][method] = retriever
            print(f"  indexed {corpus_name} {method} in {index_seconds[corpus_name][method]:.0f} s", flush=True)
        if "hybrid" in args.methods:
            fusion_depth = args.depth if corpus_name == "paragraph" else args.proposition_depth
            retrievers[corpus_name]["hybrid"] = HybridRRF(
                [retrievers[corpus_name]["bm25"], retrievers[corpus_name]["dense"]], k_rrf=DEFAULT_RRF_K, depth=fusion_depth
            )
            index_seconds[corpus_name]["hybrid"] = index_seconds[corpus_name]["bm25"] + index_seconds[corpus_name]["dense"]

    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    gold = {q.qid: [frozenset(position[d] for d in q.relevant_ids)] for q in questions}
    query_sets = {"original": {q.qid: q.question for q in questions}}
    if canonical:
        query_sets["canonical"] = canonical
    encoder = encoders.get("minilm")
    document_lengths = encoder.num_tokens(data.texts) if encoder else []
    proposition_lengths = encoder.num_tokens(proposition_texts) if encoder else []
    summary = {
        "split": split,
        "sample": Path(args.sample).name,
        "cache": str(cache_path.relative_to(ROOT) if cache_path.is_relative_to(ROOT) else cache_path),
        "model": args.model,
        "query_cache": str(Path(args.query_cache)) if args.query_cache else None,
        "query_model": args.query_model,
        "query_canonicalization": canonical is not None,
        "n_evaluated": len(questions),
        "n_documents": len(document_ids),
        "n_documents_with_propositions": len(propositions),
        "n_propositions": len(proposition_texts),
        "retrieval_unit": "original passage",
        "corpus_scope": "full corpus",
        "ks": args.ks,
        "depth": args.depth,
        "proposition_depth": args.proposition_depth,
        "rrf_k": DEFAULT_RRF_K,
        "dense_truncation": {
            "max_seq_length": encoder.max_seq_length if encoder else None,
            "measured": encoder is not None,
            "documents_truncated": sum(n > encoder.max_seq_length for n in document_lengths),
            "documents_total": len(document_lengths),
            "propositions_truncated": sum(n > encoder.max_seq_length for n in proposition_lengths),
            "propositions_total": len(proposition_lengths),
        },
        "methods": {},
        "paired_differences": {},
    }

    for method in args.methods:
        per_experiment: dict[str, dict[str, dict[str, float]]] = {}
        for query_name, queries in query_sets.items():
            for corpus_name in corpora:
                name = f"{corpus_name}-{query_name}-{method}"
                retriever = retrievers[corpus_name][method]
                started = time.perf_counter()
                rankings = {}
                for q in questions:
                    if corpus_name == "paragraph":
                        rankings[q.qid] = retriever.search(queries[q.qid], args.depth)
                    else:
                        rankings[q.qid] = search_parents(retriever, parent_of, queries[q.qid], args.depth, args.proposition_depth)
                search_ms = 1000 * (time.perf_counter() - started) / len(questions)
                metrics = {q.qid: question_metrics([p for p, _ in rankings[q.qid]], gold[q.qid], args.ks) for q in questions}
                per_experiment[name] = metrics
                summary["methods"][name] = {
                    "name": f"{retriever.name} over {'passages' if corpus_name == 'paragraph' else 'propositions'}"
                            + (" with canonical queries" if query_name == "canonical" else ""),
                    "index_s_total": index_seconds[corpus_name][method],
                    "search_ms_per_query": search_ms,
                    "results": {"all": {"n": len(questions), **{
                        metric: mean_ci([metrics[q.qid][metric] for q in questions]) for metric in metrics[questions[0].qid]
                    }}},
                }
                with (output_dir / f"{name}.run.jsonl").open("w", encoding="utf-8") as stream:
                    for q in questions:
                        stream.write(json.dumps({
                            "qid": q.qid, "question": q.question, "retrieval_query": queries[q.qid],
                            "gold_sets": [sorted(q.relevant_ids)],
                            "ranked": [{"document_id": document_ids[p], "score": round(score, 4)} for p, score in rankings[q.qid]],
                            "metrics": metrics[q.qid],
                        }) + "\n")
                print(f"  {name}: " + "  ".join(
                    f"{m}={summary['methods'][name]['results']['all'][m][0]:.3f}" for m in ("R@5", "R@10", "MRR", "nDCG@10")
                ), flush=True)
        pairs = [(f"proposition-original-{method}", f"paragraph-original-{method}")]
        if canonical:
            pairs += [
                (f"paragraph-canonical-{method}", f"paragraph-original-{method}"),
                (f"proposition-canonical-{method}", f"proposition-original-{method}"),
                (f"proposition-canonical-{method}", f"paragraph-canonical-{method}"),
                # both changes together against the plain baseline
                (f"proposition-canonical-{method}", f"paragraph-original-{method}"),
            ]
        for higher, lower in pairs:
            summary["paired_differences"][f"{higher} - {lower}"] = {
                metric: mean_ci([per_experiment[higher][q.qid][metric] - per_experiment[lower][q.qid][metric] for q in questions])
                for metric in TABLE_METRICS
            }

    (output_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    (output_dir / "summary.md").write_text(render_markdown(summary), encoding="utf-8")
    print(f"wrote {output_dir}")


if __name__ == "__main__":
    main()
