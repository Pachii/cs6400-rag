"""Verify and package FiQA-only QA results, citations, examples, and report-ready tables."""
from __future__ import annotations

import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ragsys.fiqa import load_split
from ragsys.fiqa_evaluation import PROMPT_VERSION, answer_metrics, validate_judgment
from ragsys.metrics import mean_ci, question_metrics
from scripts.evaluate_fiqa_answers import read_rows
from scripts.run_fiqa_qa_experiment import VARIANTS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    out = ROOT / "results/fiqa_qa"
    sample_path = ROOT / "data/samples/fiqa_qa_20_seed42.json"
    sample = json.loads(sample_path.read_text())
    qids = [r["qid"] for r in sample["questions"]]
    data = load_split("test")
    questions = data.by_qid()
    full_sample = ROOT / "data/samples/fiqa_test_648_seed42.json"
    all_qids = {r["qid"] for r in json.loads(full_sample.read_text())["questions"]}
    retrieval_dir = ROOT / "results/fiqa_experiment/retrieval"
    retrieval_summary = json.loads((retrieval_dir / "summary.json").read_text())
    require(len(qids) == 20 and len(set(qids)) == 20 and set(qids) <= all_qids, "invalid QA sample")
    require(len(all_qids) == 648 and retrieval_summary["n_evaluated"] == 648, "retrieval must cover all test queries")
    files = [sample_path, full_sample, retrieval_dir / "summary.json", retrieval_dir / "summary.md"]
    retrieval, answer_sets, summaries = {}, {}, {}
    for name, result in retrieval_summary["methods"].items():
        path = retrieval_dir / f"{name}.run.jsonl"
        rows = read_rows(path)
        require(set(rows) == all_qids, f"incomplete retrieval {name}")
        for qid, row in rows.items():
            ids = [r["document_id"] for r in row["ranked"]]
            require(len(ids) == len(set(ids)) and all(d in data.documents for d in ids), f"invalid ranking {name}:{qid}")
            gold = questions[qid].relevant_ids
            require(row["gold_sets"] == [sorted(gold)], f"wrong relevance labels {qid}")
            computed = question_metrics(ids, [gold], [1, 3, 5, 10])
            require(all(abs(computed[m] - row["metrics"][m]) < 1e-10 for m in computed), f"wrong retrieval metrics {qid}")
        for metric in ("R@5", "R@10", "MRR", "nDCG@10"):
            value = mean_ci([r["metrics"][metric] for r in rows.values()])
            require(all(abs(a-b) < 1e-10 for a,b in zip(value, result["results"]["all"][metric])), "retrieval summary mismatch")
        retrieval[name] = rows
        files.append(path)
    for name in VARIANTS:
        folder = out / name
        path = folder / "evaluated.answers.jsonl"
        rows = read_rows(path)
        summary = json.loads((folder / "summary.json").read_text())
        require(set(rows) == set(qids) and summary["n_questions"] == len(qids), f"incomplete QA {name}")
        require(summary["judge_prompt_version"] == PROMPT_VERSION, "mixed judge prompt versions")
        for qid, row in rows.items():
            require(row["question"] == questions[qid].question, "wrong original question")
            expected = [r["document_id"] for r in retrieval[name][qid]["ranked"][:5]]
            require([r["document_id"] for r in row["sources"]] == expected, "wrong top-5 provenance")
            for source in row["sources"]:
                require(source["text"] == data.documents[source["document_id"]].text, "wrong source text")
            reference_ids = [r["document_id"] for r in row["reference_documents"]]
            require(reference_ids == sorted(questions[qid].relevant_ids), "wrong qrel references")
            for reference in row["reference_documents"]:
                require(reference["text"] == data.documents[reference["document_id"]].text, "wrong reference text")
            judgment = validate_judgment(row["evaluation"]["judgment"], row["sources"], row["answer"])
            require(row["supporting_evidence"] == judgment["supporting_evidence"], "citation mismatch")
            expected_metrics = answer_metrics(judgment, row["answer"])
            require(row["qa_metrics"] == expected_metrics, "wrong answer metric")
        for metric, stats in summary["metrics"].items():
            values = [r["qa_metrics"][metric] for r in rows.values() if r["qa_metrics"][metric] is not None]
            require(stats["n"] == len(values), "wrong assessment denominator")
            if values:
                mean, ci = mean_ci(values)
                require(abs(mean-stats["mean"]) < 1e-10 and abs(ci-stats["ci95_half_width"]) < 1e-10, "QA summary mismatch")
        answer_sets[name], summaries[name] = rows, summary
        files += [path, folder / "summary.json", folder / f"{name}.run.answers.jsonl", folder / f"{name}.run.summary.json"]
    lines = ["# FiQA end to end QA and provenance", "",
             "Retrieval was evaluated on all 648 FiQA test queries against the complete 57,638-document corpus. "
             "Secondary answer generation and assessment use a fixed, uniformly sampled 20-query subset (seed 42), "
             "with identical queries across four hybrid conditions and five original documents per answer. "
             "The QA sample was selected independently of retrieval outcomes and generated answers. "
             "In the existing condition labels, paragraph means an original FiQA document, proposition means "
             "proposition indexing mapped back to original documents, and original/canonical denotes the retrieval query form. "
             "Generation always receives the original question and retrieved original document text.", "",
             "## Answer assessment", "",
             "FiQA supplies document relevance judgments, not reference answer strings. We therefore report exploratory "
             "LLM-judged proxies rather than Exact Match or token F1. The judge sees the original question, generated answer, "
             "retrieved documents, and qrel-relevant original documents. Gold documents are never supplied to answer generation. "
             "Both generator and judge use GPT-6 Luna. Correctness is 0 (incorrect or unjustified abstention), "
             "1 (partially correct), or 2 (correct and sufficiently complete), relative to the relevant documents. "
             "Unassessable cases are excluded from correctness denominators and counted explicitly. "
             "Explicit abstentions receive zero correctness credit on assessable questions, even if the judge assigned partial credit; "
             "raw judgments are preserved for audit. QrelAnswerScore is the resulting correctness divided by two. Faithfulness assesses support in retrieved context, separately "
             "from correctness; an honest abstention can be faithful but incorrect.", "",
             "| Condition | Assessed | QrelAnswerScore | Fully correct rate | Faithful rate | Addresses question rate | Supporting citation rate | Abstentions |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, summary in summaries.items():
        cells = [f"{summary['metrics'][m]['mean']:.3f}" if summary['metrics'][m]['mean'] is not None else "N/A"
                 for m in ("QrelAnswerScore", "FullyCorrect", "Faithful", "AnswersQuestion", "HasSupportingCitation")]
        lines.append(f"| {name} | {summary['n_assessable']}/{len(qids)} | {' | '.join(cells)} | {summary['n_abstentions']} |")
    lines += ["", "The Assessed column gives the correctness denominator; other rates use all 20 answers. Full counts and normal-approximation 95% intervals are in each condition's summary.json. "
              "This 20-query QA study is exploratory; it does not establish population-level superiority.", "",
              "## Retrieval on the complete test split", "",
              "| Condition | Recall@5 | Recall@10 | nDCG@10 | Search ms/query |", "|---|---:|---:|---:|---:|"]
    for name, result in retrieval_summary["methods"].items():
        values = result["results"]["all"]
        lines.append(f"| {name} | {values['R@5'][0]:.3f} | {values['R@10'][0]:.3f} | {values['nDCG@10'][0]:.3f} | {result['search_ms_per_query']:.2f} |")
    baseline_name, combined_name = "paragraph-original-hybrid", "proposition-canonical-hybrid"
    common = [qid for qid in qids if answer_sets[baseline_name][qid]["qa_metrics"]["QrelAnswerScore"] is not None
              and answer_sets[combined_name][qid]["qa_metrics"]["QrelAnswerScore"] is not None]
    lines += ["", "## Observed results", ""]
    if common:
        differences = [answer_sets[combined_name][qid]["qa_metrics"]["QrelAnswerScore"]
                       - answer_sets[baseline_name][qid]["qa_metrics"]["QrelAnswerScore"] for qid in common]
        delta, interval = mean_ci(differences)
        lines += [f"The combined method minus the original-document/original-query hybrid has a paired "
                  f"QrelAnswerScore difference of {delta:+.3f} ± {interval:.3f} (normal-approximation 95% interval, "
                  f"{len(common)} commonly assessable questions). This small, LLM-assessed study is exploratory.", ""]
    base_ndcg = retrieval_summary["methods"][baseline_name]["results"]["all"]["nDCG@10"][0]
    combined_ndcg = retrieval_summary["methods"][combined_name]["results"]["all"]["nDCG@10"][0]
    lines += [f"On the full retrieval test, nDCG@10 is {base_ndcg:.3f} for the original hybrid and "
              f"{combined_ndcg:.3f} for the combined method. Interpret the full retrieval test separately from "
              "the smaller QA study. High faithfulness does not establish high answer accuracy: an abstention "
              "may be faithful, and a supported answer may still omit relevant information.", ""]
    lines += ["", "## Generation and assessment time", "",
              "| Condition | Generation mean seconds/answer | Assessment mean seconds/answer |", "|---|---:|---:|"]
    for name, summary in summaries.items():
        lines.append(f"| {name} | {summary['generation_call_seconds_all_answers']/len(qids):.2f} | {summary['evaluation_call_seconds_all_answers']/len(qids):.2f} |")
    lines += ["", "Call times include CLI startup, transport, retries and service delays, not just model inference. "
              "The means summarize stored per-answer call records, including reused checkpoints; they are not fresh-run wall times. "
              "Abandoned/failed attempts outside those retained records are not fully accounted for. "
              "Per-answer CLI token counts are retained when reported. They are not a billing breakdown, so no dollar cost is inferred. "
              "Retrieval indexing and search timings remain separate in the retrieval summary.", "",
              "## Provenance and limitations", "",
              "Every answer retains its original question, retrieval run, top-five original document IDs and exact source text. "
              "Each FiQA corpus entry is one retrieval chunk, so its document ID identifies both the chunk and original source document. "
              "The assessor identifies supporting retrieved-document IDs and exact quoted spans. IDs and quotes are checked "
              "against the retrieved corpus text; whitespace/capitalization formatting differences are aligned back to exact original spans, "
              "while reference-only citations and wording or punctuation mismatches are rejected. "
              "An answer with no supporting evidence retains its retrieved context and is explicitly identified rather than receiving fabricated citations.", "",
              "Document relevance is a weaker supervision signal than reference-answer correctness. Relevant documents may be incomplete, "
              "outdated, or mutually inconsistent. Using the same model family for generation and assessment can introduce bias. "
              "Exact-quote validation confirms provenance, not logical entailment; support judgments remain model assessments. "
              "Equal top-k documents do not guarantee equal prompt token budgets. No iterative retrieval loop is used.", "",
              "See examples.md for representative answers, source quotes, and assessment rationales. "
              "evidence.zip contains all 80 generated/assessed answers and the complete retrieval rankings. "
              "manifest.json records coverage and artifact hashes.", ""]
    (out / "summary.md").write_text("\n".join(lines))
    examples = ["# FiQA answers with supporting evidence", "", "These are diagnostic examples, not an accuracy sample. "
                "All sampled answers are included in the evidence archive. Selected below are the first fully correct "
                "and first imperfect/unassessable case in sample order, where available, per condition.", ""]
    for name, rows in answer_sets.items():
        examples += [f"## {name}", ""]
        for positive in (True, False):
            candidates = [qid for qid in qids if (rows[qid]["evaluation"]["judgment"]["correctness"] == 2) == positive]
            if not candidates:
                continue
            row = rows[candidates[0]]
            examples += [f"### Query {row['qid']}", "", f"Question: {row['question']}", "", f"Answer: {row['answer']}", "",
                         "Retrieved document IDs: " + ", ".join(s["document_id"] for s in row["sources"]) + ".", "",
                         f"Assessment: {json.dumps(row['qa_metrics'])}", "", row["evaluation"]["judgment"]["rationale"], ""]
            for citation in row["supporting_evidence"]:
                examples += [f"Supporting document {citation['document_id']}:", "", "> " + citation["quote"].replace("\n", "\n> "), ""]
            if not row["supporting_evidence"]:
                examples += ["No supporting retrieved-source quote was identified. Full supplied context is retained in the answer record.", ""]
    (out / "examples.md").write_text("\n".join(examples))
    combined = {"retrieval_queries": 648, "qa_queries": len(qids), "conditions": summaries,
                "answer_count": sum(len(rows) for rows in answer_sets.values()),
                "methodology": "LLM-judged qrel-document-based QA proxies, distinct from official reference-answer accuracy"}
    (out / "summary.json").write_text(json.dumps(combined, indent=2))
    environment = {"python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
                   "packages": {p: version(p) for p in ("torch", "sentence-transformers", "faiss-cpu", "datasets", "numpy")},
                   "dense_model": "sentence-transformers/all-MiniLM-L6-v2", "generator_and_judge": "gpt-6-luna",
                   "answer_prompt_version": "fiqa-grounded-answer-v1", "judge_prompt_version": PROMPT_VERSION,
                   "top_k": 5, "qa_seed": 42, "qa_selection": sample["selection"]}
    (out / "environment.json").write_text(json.dumps(environment, indent=2))
    files += [out / name for name in ("summary.md", "summary.json", "examples.md", "environment.json")]
    files += [ROOT / path for path in (
        "scripts/run_fiqa_answer_generation.py", "scripts/evaluate_fiqa_answers.py",
        "scripts/run_fiqa_qa_experiment.py", "scripts/summarize_fiqa_qa.py",
        "ragsys/fiqa_evaluation.py", "scripts/run_qasper_answer_generation.py",
        "ragsys/fiqa.py", "ragsys/metrics.py", "ragsys/retrievers.py",
    )]
    manifest = {"retrieval_queries": 648, "retrieval_conditions": len(retrieval), "qa_queries": len(qids),
                "qa_conditions": len(answer_sets), "answers": combined["answer_count"],
                "checks": ["sample coverage", "retrieval ground truth and metrics", "answer top-5 original-source IDs and text",
                           "qrel-reference IDs and text", "exact supporting quotes", "QA metric and summary recomputation"],
                "files": {str(p.relative_to(ROOT)): {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size} for p in files}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    with zipfile.ZipFile(out / "evidence.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files + [out / "manifest.json"]:
            archive.write(path, str(path.relative_to(ROOT)))
    print(f"Verified {combined['answer_count']} FiQA answers across four conditions and all retrieval results; wrote {out}")


if __name__ == "__main__":
    main()
