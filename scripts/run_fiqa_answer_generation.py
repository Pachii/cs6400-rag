"""Generate grounded FiQA answers from saved document rankings; no reference QA scores exist."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.fiqa import DATA_DIR, load_split
from ragsys.propositions import api_key_from_environment
from scripts.run_qasper_answer_generation import _digest, _generate_api, _generate_codex, _parse_answer

PROMPT_VERSION = "fiqa-grounded-answer-v1"


def load_rankings(path: Path, data) -> dict[str, list[str]]:
    """Validate saved original-document rankings before making any model calls."""
    rankings = {}
    questions = data.by_qid()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            record = json.loads(line)
            qid = record["qid"]
            ids = [item["document_id"] for item in record["ranked"]]
            if qid not in questions or qid in rankings:
                raise ValueError("unknown or duplicate query")
            if len(set(ids)) != len(ids) or any(d not in data.documents for d in ids):
                raise ValueError("unknown or duplicate document")
            rankings[qid] = ids
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid retrieval run at {path}:{number}: {exc}") from exc
    return rankings


def run(args) -> dict:
    sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    data = load_split(sample["split"], args.data_dir)
    by_qid = data.by_qid()
    ids = [item["qid"] for item in sample["questions"]]
    if not ids or len(set(ids)) != len(ids) or any(qid not in by_qid for qid in ids):
        raise ValueError("sample must contain unique known query IDs")
    if args.max_questions is not None:
        ids = ids[:args.max_questions]
    run_path = Path(args.retrieval_run)
    rankings = load_rankings(run_path, data)
    if any(qid not in rankings for qid in ids):
        raise ValueError("retrieval run is missing sample questions")
    safe_model = "".join(c if c.isalnum() or c in "._-" else "-" for c in args.model)
    cache_path = Path(args.cache) if args.cache else ROOT / "data/answers" / f"fiqa.{run_path.stem}.{safe_model}.jsonl"
    cache = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if record["prompt_version"] != PROMPT_VERSION:
                raise ValueError("unsupported FiQA answer cache prompt version")
            _parse_answer(json.dumps(record))
            cache[record["qid"]] = record
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{run_path.stem}.answers.jsonl"
    api_key = api_key_from_environment() if args.backend == "api" else None
    generated, elapsed, abstentions = 0, 0.0, 0
    started_run = time.perf_counter()
    inputs = {}
    for qid in ids:
        question = by_qid[qid].question
        contexts = [{"pid": did, "text": data.documents[did].text} for did in rankings[qid][:args.top_k]]
        input_hash = _digest([qid, question, args.backend, args.base_url, args.model, PROMPT_VERSION, contexts])
        inputs[qid] = (question, contexts, input_hash)

    def generate(qid):
        question, contexts, input_hash = inputs[qid]
        started = time.perf_counter()
        telemetry = {}
        if args.backend == "codex":
            answer = _generate_codex(args.model, question, contexts, args.timeout, "financial document", telemetry=telemetry)
        else:
            answer = _generate_api(args.base_url, args.model, api_key, question, contexts, args.timeout, "financial document", telemetry=telemetry)
        return {"qid": qid, "answer": answer, "input_sha256": input_hash,
                "prompt_version": PROMPT_VERSION, "model": args.model,
                "backend": args.backend, "generation_seconds": time.perf_counter() - started, "usage": telemetry}

    pending = [qid for qid in ids if qid not in cache or cache[qid].get("input_sha256") != inputs[qid][2]]
    # Only model calls run concurrently. One writer checkpoints completed records.
    workers = getattr(args, "workers", 1)
    failures = []
    with ThreadPoolExecutor(max_workers=workers) as pool, cache_path.open("a", encoding="utf-8") as stream:
        futures = {pool.submit(generate, qid): qid for qid in pending}
        for future in as_completed(futures):
            try:
                record = future.result()
            except Exception as exc:
                failures.append((futures[future], str(exc)))
                print(f"answer failed: {failures[-1]}", flush=True)
                continue
            cache[record["qid"]] = record
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            generated += 1
            elapsed += record["generation_seconds"]
            if generated % 5 == 0 or generated == len(pending):
                print(f"completed {generated}/{len(pending)} new answers ({len(ids) - len(pending)} cached)", flush=True)
    if failures:
        raise RuntimeError(f"{len(failures)} answer calls failed; successful answers checkpointed. First failure: {failures[0]}")
    with output_path.open("w", encoding="utf-8") as output:
        for qid in ids:
            question, contexts, _ = inputs[qid]
            record = cache[qid]
            abstentions += record["answer"] == "Unanswerable"
            output.write(json.dumps({**record, "question": question,
                "retrieval_run": str(run_path),
                "sources": [{"document_id": c["pid"], "text": c["text"], "rank": i}
                            for i, c in enumerate(contexts, 1)],
                "provenance_scope": "retrieved context supplied to model; not verified answer citations",
            }, ensure_ascii=False) + "\n")
    summary = {"split": sample["split"], "sample": str(args.sample), "retrieval_run": str(run_path),
               "model": args.model, "backend": args.backend, "prompt_version": PROMPT_VERSION,
               "top_k": args.top_k, "n_questions": len(ids), "n_generated_this_run": generated,
               "generation_seconds_this_run": elapsed, "n_unanswerable": abstentions,
               "wall_seconds_this_run": time.perf_counter() - started_run, "workers": workers,
               "generation_seconds_all_answers": sum(cache[qid]["generation_seconds"] for qid in ids),
               "qa_metrics": None, "qa_metrics_reason": "BEIR FiQA supplies qrels, not reference answers; EM/F1 are unavailable.",
               "run_file": str(output_path)}
    (output_dir / f"{run_path.stem}.summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", default=ROOT / "data/samples/fiqa_test_648_seed42.json")
    parser.add_argument("--data-dir", default=DATA_DIR)
    parser.add_argument("--retrieval-run", required=True)
    parser.add_argument("--backend", choices=("api", "codex"), default="api")
    parser.add_argument("--base-url")
    parser.add_argument("--model", required=True)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--workers", type=int, default=1, help="concurrent independent model calls")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--max-questions", type=int)
    parser.add_argument("--cache")
    parser.add_argument("--out-dir", default=ROOT / "results/fiqa_answers")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.top_k < 1 or args.timeout <= 0 or (args.max_questions is not None and args.max_questions < 1):
        parser.error("top-k, timeout and max-questions must be positive")
    if args.backend == "api":
        url = urlsplit(args.base_url or "")
        if url.scheme not in {"http", "https"} or not url.netloc or url.username or url.password:
            parser.error("API backend requires an http(s) --base-url without embedded credentials")
    elif args.base_url:
        parser.error("--base-url is only supported with --backend api")
    print(json.dumps(run(args), indent=2))


if __name__ == "__main__":
    main()
