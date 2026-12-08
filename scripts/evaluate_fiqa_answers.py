"""Assess FiQA generated answers against qrel documents and verify retrieved-source citations."""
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
from ragsys.fiqa_evaluation import PROMPT_VERSION, answer_metrics, generate_judgment, judge_prompt, validate_judgment
from ragsys.metrics import mean_ci
from ragsys.propositions import api_key_from_environment
from scripts.run_qasper_answer_generation import _digest


def read_rows(path):
    result = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["qid"] in result:
            raise ValueError(f"duplicate qid in {path}")
        result[row["qid"]] = row
    return result


def evaluate(args):
    sample = json.loads(Path(args.sample).read_text())
    data = load_split(sample["split"], args.data_dir)
    questions = data.by_qid()
    qids = [r["qid"] for r in sample["questions"]]
    if not qids or len(qids) != len(set(qids)) or any(q not in questions for q in qids):
        raise ValueError("sample must contain unique known queries")
    answers = read_rows(args.answers)
    if set(answers) != set(qids):
        raise ValueError("answer coverage must exactly match the evaluation sample")
    inputs = {}
    for qid in qids:
        row = answers[qid]
        if row["question"] != questions[qid].question or not isinstance(row["answer"], str) or not row["answer"].strip():
            raise ValueError(f"invalid answer/question for {qid}")
        retrieved = row["sources"]
        ids = [s["document_id"] for s in retrieved]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate sources for {qid}")
        for source in retrieved:
            if source["document_id"] not in data.documents or source["text"] != data.documents[source["document_id"]].text:
                raise ValueError(f"unknown or mismatched source for {qid}")
        references = [{"document_id": did, "text": data.documents[did].text} for did in sorted(questions[qid].relevant_ids)]
        system, user = judge_prompt(row["question"], row["answer"], retrieved, references)
        digest = _digest([PROMPT_VERSION, args.model, args.backend, args.base_url, system, user])
        inputs[qid] = (system, user, digest, references)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cache_path = Path(args.cache) if args.cache else ROOT / "data/answers/fiqa_judgments.jsonl"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = {}
    if cache_path.exists():
        for line in cache_path.read_text().splitlines():
            row = json.loads(line)
            cache[row["input_sha256"]] = row
    pending = [qid for qid in qids if inputs[qid][2] not in cache]
    api_key = api_key_from_environment() if args.backend == "api" else None

    def judge(qid):
        system, user, digest, _ = inputs[qid]
        started = time.perf_counter()
        # A malformed or inexact quote is retried, never silently accepted.
        retry_user = user
        for attempt in range(3):
            try:
                result, usage = generate_judgment(system, retry_user, args.model, args.backend, args.base_url, api_key, args.timeout)
                result = validate_judgment(result, answers[qid]["sources"], answers[qid]["answer"])
                return {"qid": qid, "input_sha256": digest, "prompt_version": PROMPT_VERSION,
                        "judge_model": args.model, "judgment": result, "usage": usage,
                        "evaluation_seconds": time.perf_counter() - started}
            except (ValueError, RuntimeError) as exc:
                if attempt == 2:
                    raise
                print(f"retrying judgment {qid}: {exc}", flush=True)
                retry_user = user + "\n\nThe previous response failed validation: " + str(exc) + "\nReturn a corrected assessment. Copy quotes exactly from retrieved_documents, preserving punctuation and whitespace; do not paraphrase quotes."
    failures, generated = [], 0
    wall_started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool, cache_path.open("a", encoding="utf-8") as stream:
        futures = {pool.submit(judge, qid): qid for qid in pending}
        for future in as_completed(futures):
            try:
                record = future.result()
                cache[record["input_sha256"]] = record
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                stream.flush()
                generated += 1
                print(f"judged {generated}/{len(pending)} new answers", flush=True)
            except Exception as exc:
                failures.append((futures[future], str(exc)))
                print(f"judgment failed: {failures[-1]}", flush=True)
    if failures:
        raise RuntimeError(f"{len(failures)} judgments failed; successes checkpointed: {failures[:2]}")
    metrics, evaluated = [], []
    for qid in qids:
        record = cache[inputs[qid][2]]
        judgment = validate_judgment(record["judgment"], answers[qid]["sources"], answers[qid]["answer"])
        values = answer_metrics(judgment, answers[qid]["answer"])
        metrics.append(values)
        evaluated.append({**answers[qid], "evaluation": record,
                          "reference_documents": inputs[qid][3],
                          "supporting_evidence": judgment["supporting_evidence"], "qa_metrics": values,
                          "scoring_note": "Explicit abstentions receive zero correctness credit when assessable; raw judge output is retained."})
    output_path = out / "evaluated.answers.jsonl"
    output_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in evaluated), encoding="utf-8")
    summary = {"sample": str(args.sample), "answers": str(args.answers), "n_questions": len(qids),
               "judge_model": args.model, "judge_prompt_version": PROMPT_VERSION,
               "metric_type": "LLM-judged qrel-document-based proxy; not official reference-answer accuracy",
               "n_assessable": sum(m["QrelAnswerScore"] is not None for m in metrics),
               "n_abstentions": sum(r["answer"].strip().lower() == "unanswerable" for r in evaluated),
               "metrics": {name: {"n": len(values), "mean": mean_ci(values)[0], "ci95_half_width": mean_ci(values)[1]} if values else {"n": 0, "mean": None, "ci95_half_width": None}
                           for name in metrics[0] for values in [[m[name] for m in metrics if m[name] is not None]]},
               "n_judged_this_run": generated, "evaluation_wall_seconds_this_run": time.perf_counter() - wall_started,
               "evaluation_call_seconds_all_answers": sum(r["evaluation"]["evaluation_seconds"] for r in evaluated),
               "generation_call_seconds_all_answers": sum(r["generation_seconds"] for r in evaluated),
               "run_file": str(output_path),
               "limitations": ["Qrels mark document relevance, not answer correctness or completeness.",
                               "Generator and judge use the same model family; judgment bias and errors are possible.",
                               "Exact citation quotes and source IDs are checked mechanically; entailment is LLM-assessed.",
                               "The fixed 20-query subset is exploratory; intervals are normal approximations."]}
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", default=ROOT / "data/samples/fiqa_qa_20_seed42.json")
    parser.add_argument("--data-dir", default=DATA_DIR)
    parser.add_argument("--answers", required=True)
    parser.add_argument("--backend", choices=("api", "codex"), default="codex")
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--base-url")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--cache")
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    if args.workers < 1 or args.timeout <= 0:
        parser.error("workers and timeout must be positive")
    if args.backend == "api":
        url = urlsplit(args.base_url or "")
        if url.scheme not in ("http", "https") or not url.netloc or url.username or url.password:
            parser.error("API backend requires an http(s) --base-url without embedded credentials")
    elif args.base_url:
        parser.error("--base-url is only supported for API backend")
    evaluate(args)


if __name__ == "__main__":
    main()
