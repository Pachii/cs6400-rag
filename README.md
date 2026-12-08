# CS6400 RAG Project

FiQA processing and baseline retrieval now follow the QASPER structure. See
[FiQA processing and recorded differences](docs/fiqa-processing.md) for the exact
dataset adaptations and unchanged retrieval parameters. The earlier
[FiQA plan](docs/fiqa-plan.md) records preparation history.

## FiQA Baseline Retrieval

With the project environment active:

```bash
python scripts/make_fiqa_sample.py --split test --seed 42
python scripts/run_fiqa_retrieval.py --methods bm25
# Requires the same MiniLM/FAISS dependencies as QASPER:
python scripts/run_fiqa_retrieval.py --methods bm25 dense hybrid
```

The default sample includes all 648 test queries. Each searches the complete
57,638-document corpus; documents are not split. Metrics use original document
relevance labels. Results go to `results/fiqa/` in the same run/summary formats as
QASPER, with `document_id` replacing paragraph IDs. No generative LLM calls are
made. Missing FiQA data is downloaded to `data/fiqa/` on first use and checked
against the official archive checksum.

## FiQA Dataset Inspection

The official BEIR FiQA archive and extracted corpus, queries, and qrels are stored
locally under `data/fiqa/`, which is ignored by Git. A fresh clone needs its own
download from the [official BEIR archive](https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/fiqa.zip).
Place `fiqa.zip` in `data/fiqa/` and its extracted `corpus.jsonl`, `queries.jsonl`,
and `qrels/` directly in that same directory.

Validate the downloaded dataset and regenerate document-length statistics with
the standard library only (no model calls or additional dependencies):

```bash
python3 tests/test_fiqa_dataset.py
```

Results are in [the inspection summary](results/fiqa_inspection/summary.md) and
`results/fiqa_inspection/summary.json`. Lengths are measured in words and
characters, not model tokens. Missing local data is skipped during ordinary test
discovery; direct execution of the inspection script requires the dataset.

## Setup

Create and activate a virtual environment:

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

```powershell
# Windows PowerShell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The retrieval and proposition-generation scripts run on CPU; a CUDA-specific PyTorch install is optional and only relevant to supported NVIDIA GPU environments.

`ragsys/qasper.py` loads QASPER v0.3 from Hugging Face on first use and caches it in `~/.cache/huggingface`. The MiniLM model used by dense retrieval is also downloaded and cached by its model library on first use. Neither cache is stored in `.venv`.

## Baseline Retrieval

With the virtual environment active:

```bash
python scripts/make_sample.py --split test --n 600 --seed 42
python scripts/run_qasper_retrieval.py --sample data/samples/qasper_test_600_seed42.json
python -m pytest -q tests
```

The runner compares BM25, MiniLM dense retrieval, and their reciprocal-rank-fusion hybrid. These baseline runs do not call a generative LLM.

`results/qasper_full_test/` holds a run on all 1,451 test questions (`--n 1451`), for tighter confidence intervals. Results from the default run go to `results/qasper/`: `summary.md` (main table), `summary.json` (all metrics, by answer type, 95% confidence intervals, and timing), and one `<method>.run.jsonl` per method with the top-100 ranked paragraphs for every question.

## Proposition Generation (LLM)

The baseline retrieval runs do not call a generative LLM. This separate, opt-in step turns each paragraph from papers referenced in a QASPER sample into self-contained propositions and stores them in a resumable JSONL cache. It supports the Codex CLI and OpenAI-compatible Chat Completions endpoints such as Ollama.

For Codex, install the CLI, sign in with `codex login`, and select a model available to your CLI account. To test GPT-6 Luna on two uncached paragraphs, run:

```powershell
python scripts/generate_propositions.py --backend codex --model gpt-6-luna --max-new-paragraphs 2
```

The Codex backend uses the CLI's saved sign-in and starts one non-interactive run per uncached paragraph.

For local Ollama, install/start Ollama, pull a chat model, and make sure its local server is running. For example:

```bash
# One-time model download; Ollama's app may start the server automatically.
ollama pull qwen2.5-coder:7b

# From the project root, with the Python virtual environment active:
python scripts/generate_propositions.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --base-url http://localhost:11434/v1 \
  --model qwen2.5-coder:7b \
  --max-new-paragraphs 5
```

`--max-new-paragraphs 5` limits this run to five *uncached* paragraphs. Remove that option to process all remaining paragraphs. The sample selects questions, then the script processes every paragraph from every paper referenced by those questions, so a 600-question sample can involve many thousands of paragraphs and model calls.

The default cache path is `data/propositions/<sample>.<model>.jsonl`. Each completed paragraph is checkpointed immediately; reruns reuse records only when source text, paper title, section, model name, and prompt version match. Each record includes paper/paragraph IDs, the source text and hashes, generated propositions, model name, prompt version, and generation timestamp. Generated caches are ignored by Git. A cache from one model is not reused for another.

The client requests JSON output. Use an endpoint/model that supports OpenAI-compatible Chat Completions and JSON mode. For a hosted endpoint, pass its API base URL and model name and set `LLM_API_KEY` in the shell environment before running. The key is not written to the cache. Paragraph text is sent to the endpoint you explicitly configure, so check that service's data handling and costs before processing a full sample. API errors or invalid model output stop the run; completed paragraphs remain cached. A Hugging Face unauthenticated-request warning is from dataset loading and is separate from the local Ollama call.

The baseline retrieval runner continues to index original paragraphs. A separate comparison runner is available below for proposition indexing and paragraph-level evaluation.

## Proposition Retrieval Smoke Test

The proposition cache must contain generated propositions for **every paragraph** in each evaluated paper. The retrieval runner fails with the missing paper/paragraph IDs if coverage is incomplete; it never silently treats missing propositions as non-relevant.

To try the pipeline before generating the full sample, choose one paper referenced by the sample with this command:

```bash
python - <<'PY'
import json
from pathlib import Path
from ragsys.qasper import load_split

sample_path = Path("data/samples/qasper_test_600_seed42.json")
sample = json.loads(sample_path.read_text(encoding="utf-8"))
data = load_split(sample["split"])
by_qid = data.by_qid()
paper_ids = sorted({by_qid[item["qid"]].paper_id for item in sample["questions"]})
for paper_id in sorted(paper_ids, key=lambda pid: (len(data.papers[pid].paragraphs), pid)):
    print(paper_id, len(data.papers[paper_id].paragraphs))
PY
```

Generate all paragraphs for one listed paper (replace `<paper-id>` with its ID):

```bash
python scripts/generate_propositions.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --paper-id <paper-id> \
  --base-url http://localhost:11434/v1 \
  --model qwen2.5-coder:7b
```

Then compare BM25 paragraph retrieval with BM25 proposition retrieval on that paper's questions:

```bash
python scripts/run_qasper_proposition_retrieval.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --paper-id <paper-id> \
  --cache data/propositions/qasper_test_600_seed42.qwen2.5-coder-7b.jsonl \
  --model qwen2.5-coder:7b \
  --methods bm25 \
  --out-dir results/qasper_proposition_smoke
```

For the full comparison, omit `--paper-id` after generating complete cache coverage for all evaluated papers, and use `--methods bm25 dense hybrid`. The runner maps ranked propositions back to unique parent paragraphs before computing the same QASPER evidence metrics. It writes paired paragraph/proposition run files and summaries to `--out-dir`.

## Query Canonicalization

The proposal applies a shared canonical style to both document propositions and questions. The canonicalizer rewrites a question into a concise, self-contained retrieval query while preserving its information need; it must not answer the question or introduce facts. Canonical queries are cached per question, source question/title, model, and prompt version.

Generate canonical queries for every question in the same sample using an OpenAI-compatible API endpoint:

```bash
python scripts/canonicalize_qasper_queries.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --backend api \
  --base-url http://localhost:11434/v1 \
  --model qwen2.5-coder:7b
```

Alternatively, use the same Codex CLI backend as proposition generation. Codex must be installed, signed in, and able to use the requested model. Each missing question is canonicalized in its own CLI invocation; completed questions are checkpointed to the same resumable cache format. Smoke-test one question first; rerun without `--max-questions` to resume that cache and finish the full sample.

```bash
python scripts/canonicalize_qasper_queries.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --backend codex \
  --model gpt-6-luna \
  --max-questions 1
```

By default, the query cache is written to `data/query_canonicalizations/<sample>.<model>.jsonl`, which is ignored by Git. Each query is checkpointed so an interrupted run can resume.

For a one-paper smoke test, pass `--paper-id <paper-id>`; its cache filename includes that paper ID. The comparison runner can use the same `--paper-id` to evaluate just that paper.

Pass that cache to the proposition comparison runner to evaluate four paired variants on the same questions and evidence labels:

1. Original paragraphs + original questions (baseline)
2. Propositions + original questions (document proposition effect)
3. Original paragraphs + canonicalized questions (query rewrite effect)
4. Propositions + canonicalized questions (combined approach)

```bash
python scripts/run_qasper_proposition_retrieval.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --cache data/propositions/qasper_test_600_seed42.qwen2.5-coder-7b.jsonl \
  --model qwen2.5-coder:7b \
  --query-cache data/query_canonicalizations/qasper_test_600_seed42.qwen2.5-coder-7b.jsonl \
  --query-model qwen2.5-coder:7b \
  --methods bm25 dense hybrid \
  --out-dir results/qasper_canonicalized
```

Both caches must fully cover the evaluation set. Use the dev split/sample while changing prompts or tuning, then reserve the test split for final comparison. This stage evaluates retrieval only. One-pass answer generation is implemented below; the proposal's iterative retrieval loop remains future work.

## FiQA Propositions

`scripts/generate_propositions_parallel.py` writes propositions for every passage of the BEIR FiQA corpus (57,600 non-empty passages). Generation is the same as in `scripts/generate_propositions.py`: `CodexCliGenerator`, prompt version `propositions-v2`, one passage per call, GPT-6 Luna. The prompt is the same for both benchmarks and names neither. FiQA passages have no title or section, so both are left out. Only the scheduling differs: many calls run at once and every call is logged. With `--dataset qasper --sample data/samples/qasper_test_600_seed42.json` the same script fills the QASPER cache (15,872 paragraphs, 58,058 propositions).

The GPT-6 Luna run is complete: all 57,600 passages, 371,439 propositions (6.4 per passage), about 7 hours of active generation and 82 million tokens. The cache is tracked as `data/propositions/fiqa_corpus.gpt-6-luna.propositions-v2.jsonl.gz`. A run is resumable and can be continued by anyone, so the same command works to check the cache or to generate with another model. Install the Codex CLI, sign in with `codex login`, and run from the project root:

```bash
python scripts/generate_propositions_parallel.py --dataset fiqa --model gpt-6-luna
```

The first run downloads FiQA into `data/fiqa/` and unpacks the tracked cache `data/propositions/fiqa_corpus.gpt-6-luna.propositions-v2.jsonl.gz` into a working file next to it (ignored by Git, since it is over GitHub's file size limit). Passages already in the cache are skipped. Stop with Ctrl-C; the calls that are running finish first. When the run ends or is stopped it packs the working file again, so to hand the work on, commit the `.gz`:

```bash
git add data/propositions/fiqa_corpus.gpt-6-luna.propositions-v2.jsonl.gz
git commit -m "FiQA propositions: more passages"
```

If the CLI reports a usage limit, the run waits and carries on when the limit lifts. `--report` prints how many passages are left and the time and tokens spent so far, added up over the per-call logs (`calls.jsonl`) of every run on this machine:

```bash
python scripts/generate_propositions_parallel.py --dataset fiqa --model gpt-6-luna --report
```

Each run writes a folder under `logs/` (ignored by Git) with its settings, a summary, a progress log and one record per call.

For FiQA the script needs only the Python standard library. Use `--max-concurrency` to cap the number of simultaneous calls (default 256; the run settles by itself on what the service allows).

### FiQA four-way comparison

The same comparison as on QASPER (passages or propositions, original or canonicalized questions; BM25, dense and hybrid), over the full FiQA corpus and all 648 test questions. Questions are canonicalized with the same prompt as QASPER:

```bash
python scripts/canonicalize_fiqa_queries.py --backend codex --model gpt-6-luna
python scripts/run_fiqa_proposition_retrieval.py --model gpt-6-luna \
  --query-cache data/query_canonicalizations/fiqa_test.gpt-6-luna.jsonl --query-model gpt-6-luna
```

Both scripts take their questions from `data/samples/fiqa_test_648_seed42.json`. Results are written to `results/fiqa_propositions/`. Each corpus is indexed once. Proposition search takes the top 1,000 propositions from each retriever and keeps the first appearance of each parent passage; for BM25 and dense this gives the same top passages as ranking every proposition.

## Answer Generation (MVP)

After a retrieval run, `scripts/run_qasper_answer_generation.py` passes the top-k original paragraphs for each question to an explicitly configured OpenAI-compatible endpoint or the Codex CLI. It asks for an answer grounded only in those passages, uses `Unanswerable` when no passages support an answer, caches completed answers for resuming, and reports normalized Exact Match and token F1 (each maxed over QASPER annotators). Questions without mapped text evidence in the retrieval run are still included with no retrieved context. For canonicalized-query experiments, answer generation still receives the original question; only retrieval uses its canonicalized rewrite, and scoring is against the original QASPER annotations.

For example, using the paragraph + original-question BM25 run from the four-way comparison:

```bash
python scripts/run_qasper_answer_generation.py \
  --sample data/samples/qasper_test_100_seed42.json \
  --retrieval-run results/qasper_proposition_test_100/paragraph-original-bm25.run.jsonl \
  --base-url http://localhost:11434/v1 \
  --model qwen2.5-coder:7b \
  --top-k 5 \
  --out-dir results/qasper_answers_bm25
```

Use the same sample, prompt version, model, and top-k across compared retrieval variants. The default answer cache is local under `data/answers/` and ignored by Git. This script evaluates one retrieved context per question; the proposal's iterative retrieval loop is not implemented here.

To use the authenticated Codex CLI instead of an API endpoint, set `--backend codex` and omit `--base-url`. `--max-questions 1` runs a resumable one-question smoke check; remove it for the full sample. For the four-way canonicalization comparison, run this script once per paired retrieval run (paragraph/proposition corpus × original/canonical query), keeping the sample, model, and top-k fixed.

## Report-to-Code Guide

Use this map to trace the report's system description and experiments to the project code and saved evidence.

| Report component | Relevant project code | Experiments and evidence |
|---|---|---|
| Data, sampling, and evidence labels | `ragsys/qasper.py` (`load_split`, `Qasper`); `ragsys/fiqa.py` (`load_split`, `Fiqa`); `scripts/make_sample.py`; `scripts/make_fiqa_sample.py` | QASPER baseline and sample: [`results/qasper/summary.md`](results/qasper/summary.md). FiQA baseline: [`results/fiqa/summary.md`](results/fiqa/summary.md). Dataset adaptations: [`docs/fiqa-processing.md`](docs/fiqa-processing.md). |
| Sparse, dense, and hybrid retrieval | `ragsys/retrievers.py` (`BM25`, `DenseRetriever`, `SentenceEncoder`, `HybridRRF`); `ragsys/text.py` (`tokenize`); `scripts/run_qasper_retrieval.py`; `scripts/run_fiqa_retrieval.py`. The reported setup uses BM25 `k1=1.2`, `b=0.75`; normalized `all-MiniLM-L6-v2` embeddings with exact FAISS inner-product search; and RRF `k=60` with component depth 100. | QASPER: [`results/qasper/summary.md`](results/qasper/summary.md) and [`results/qasper_full_test/summary.md`](results/qasper_full_test/summary.md). FiQA: [`results/fiqa/summary.md`](results/fiqa/summary.md). The QASPER dev RRF-constant sweep is in [`results/qasper_dev_rrf_sweep/summary.md`](results/qasper_dev_rrf_sweep/summary.md). |
| Proposition generation and retrieval | `ragsys/propositions.py` (`generate_for_papers`, generator implementations, cache); `ragsys/proposition_retrieval.py` (`PropositionCorpus.from_paper`, `search_paragraphs`); `scripts/generate_propositions.py`; `scripts/generate_propositions_parallel.py`; `scripts/run_qasper_proposition_retrieval.py`; `scripts/run_fiqa_proposition_retrieval.py` | QASPER paragraph/proposition comparison: [`results/qasper_canonicalization_600/summary.md`](results/qasper_canonicalization_600/summary.md). FiQA comparison: [`results/fiqa_propositions/summary.md`](results/fiqa_propositions/summary.md). |
| Query canonicalization | `ragsys/query_canonicalization.py` (`canonicalize_questions`, `load_canonical_questions`); `scripts/canonicalize_qasper_queries.py`; `scripts/canonicalize_fiqa_queries.py` | The paired original/canonicalized-query results are included in [`results/qasper_canonicalization_600/summary.md`](results/qasper_canonicalization_600/summary.md) and [`results/fiqa_propositions/summary.md`](results/fiqa_propositions/summary.md). |
| Retrieval metrics and statistical summaries | `ragsys/metrics.py` (`question_metrics`, `mean_ci`); the QASPER and FiQA retrieval runners | Each linked retrieval summary reports the benchmark metrics and confidence intervals. The comparison summaries also report paired differences for the same questions. |
| Answer generation and QA scoring | `scripts/run_qasper_answer_generation.py` (`_answer_prompt`, `_answer_metrics`, `main`) | Aggregate results for the four hybrid variants are in [`results/qasper_answers_600/`](results/qasper_answers_600/). The script records the source paper and retrieved paragraph IDs, but the checked-in answer results are summaries rather than per-question answer/evidence examples. Regenerate and retain the per-question outputs, then verify the cited passages, before using examples to claim answer-level provenance. FiQA has retrieval relevance labels, not reference answers, so this repository does not report FiQA QA accuracy. |

### Project implementation and reused components

The project-specific implementation is in `ragsys/` and `scripts/`: this includes BM25 scoring and reciprocal-rank fusion, text tokenization, benchmark adapters and evidence mapping, proposition/query caches and orchestration, evaluation metrics, and experiment runners. Dense retrieval uses the pretrained `sentence-transformers/all-MiniLM-L6-v2` model through Sentence Transformers and exact vector search through FAISS; NumPy supports vector and metric operations. QASPER and FiQA are external benchmark datasets. Proposition, canonical-query, and answer text is generated by the configured Codex CLI or OpenAI-compatible model endpoint, not by a model implemented in this repository.

This is a project-level implementation/reuse distinction, not an individual-contributor attribution. Before submission, the team should verify who authored or modified each project file using its contribution records and add names if the report requires them. A dependency or dataset should be credited as reused input/tooling, not presented as code written by the team.

## Results

| Folder | Contents |
|---|---|
| [`results/qasper/`](results/qasper/) | Baseline retrieval (BM25, dense, hybrid) on the 600-question test sample |
| [`results/qasper_full_test/`](results/qasper_full_test/) | Baseline retrieval on all 1,451 test questions |
| [`results/qasper_dev_rrf_sweep/`](results/qasper_dev_rrf_sweep/) | Dev-split sweep of the hybrid's RRF constant |
| [`results/qasper_canonicalization_600/`](results/qasper_canonicalization_600/) | QASPER four-way comparison: paragraphs or propositions, original or canonicalized questions |
| [`results/qasper_answers_600/`](results/qasper_answers_600/) | Aggregate answer-generation results from the four hybrid runs of that comparison |
| [`results/fiqa/`](results/fiqa/) | FiQA baseline retrieval on whole passages |
| [`results/fiqa_propositions/`](results/fiqa_propositions/) | FiQA four-way comparison |
| [`results/fiqa_inspection/`](results/fiqa_inspection/), [`results/qasper_inspection/`](results/qasper_inspection/) | Dataset length statistics |
| [`results/statement_rewrite/`](results/statement_rewrite/) | Side experiment: questions rewritten as statements, with its prompt and a comparison |
| [`results/legacy/`](results/legacy/) | Early one-paper smoke tests, kept for reference |

The four-way comparisons and the answers use GPT-6 Luna with prompt versions `propositions-v2` and `canonical-query-v2`.

## File Structure

| File | Description |
|---|---|
| `ragsys/qasper.py` | Loads QASPER from Hugging Face and formats it into papers, paragraph chunks, and questions; maps gold evidence strings to paragraph IDs |
| `ragsys/text.py` | Shared tokenizer for sparse retrieval |
| `ragsys/propositions.py` | OpenAI-compatible chat client and resumable paragraph-proposition cache |
| `ragsys/proposition_retrieval.py` | Proposition corpus and paragraph-level ranking deduplication |
| `ragsys/query_canonicalization.py` | Canonical query generation cache and validation |
| `ragsys/fiqa.py` | Loads BEIR FiQA (downloaded on first use) into documents and questions |
| `ragsys/retrievers.py` | BM25, dense retriever (MiniLM + FAISS), and RRF hybrid |
| `ragsys/metrics.py` | Recall@k, Hit@k, Precision@k, MRR, and nDCG@k, maxed over annotators, with 95% confidence intervals |
| `scripts/generate_propositions_parallel.py` | Generates FiQA or QASPER propositions with many Codex CLI calls at once; resumable, logged |
| `scripts/canonicalize_fiqa_queries.py` | Canonicalizes FiQA questions with the QASPER prompt and cache format |
| `scripts/run_fiqa_proposition_retrieval.py` | FiQA passage-vs-proposition retrieval with original and canonicalized questions |
| `scripts/make_sample.py` | Makes the fixed stratified evaluation sample |
| `scripts/make_fiqa_sample.py` | Saves the fixed list of FiQA question IDs |
| `scripts/run_fiqa_retrieval.py` | Runs baseline retrieval on the full FiQA corpus |
| `scripts/generate_propositions.py` | Generates and caches propositions for papers in a QASPER sample |
| `scripts/canonicalize_qasper_queries.py` | Generates and caches canonical versions of QASPER questions |
| `scripts/run_qasper_retrieval.py` | Runs baseline retrieval methods on the sample and writes run files and summaries |
| `scripts/run_qasper_proposition_retrieval.py` | Compares original-paragraph and proposition retrieval on matching QASPER questions |
| `scripts/run_qasper_answer_generation.py` | Generates grounded answers from a saved retrieval run and reports Exact Match and token F1 |

## FiQA answer generation and report evidence

FiQA uses the same answer prompt, backends, top-k original source context, and
resumable generation flow as QASPER, with financial documents replacing paper
paragraphs. Generate from each saved ranking you want to inspect:

```bash
python scripts/run_fiqa_answer_generation.py \
  --retrieval-run results/fiqa_propositions/paragraph-original-hybrid.run.jsonl \
  --backend codex --model gpt-6-luna --max-questions 1
```

Remove `--max-questions 1` to finish the sample. For API generation, pass
`--backend api --base-url <endpoint>` and configure `LLM_API_KEY` as for QASPER.
Use identical model and top-k settings across the four retrieval conditions.
Outputs go to `results/fiqa_answers/`, with a separate summary per retrieval run.
Each answer records the original question, ranked source document IDs and full
supplied text, prompt/model metadata, and generation time. These are context
provenance records, not model-selected or independently verified citations.
Caches invalidate when the question, source text, backend, endpoint, model, or
prompt version changes. Invalid or incomplete rankings fail before generation.

BEIR FiQA has query-document relevance judgments but no reference answer strings.
The answer summary explicitly leaves QA metrics unavailable; do not treat qrels
or retrieved document text as reference answers for EM/F1. QASPER remains the
benchmark for quantitative answer accuracy. An iterative retrieval loop remains
unimplemented in both answer runners; neither runner claims agentic retrieval.

Report-to-code mapping:

| Report component | Team implementation and evidence |
|---|---|
| Corpus preparation | `ragsys/qasper.py::load_split`, `ragsys/fiqa.py::load_split`; inspection summaries under `results/*_inspection/` |
| Canonicalization | `ragsys/propositions.py`, `ragsys/query_canonicalization.py`; generation and query CLI scripts and tracked caches |
| Retrieval and fusion | `ragsys/retrievers.py::BM25`, `DenseRetriever`, `HybridRRF`; comparison runners and `results/qasper_canonicalization_600/summary.json`, `results/fiqa_propositions/summary.json` |
| Evidence evaluation | `ragsys/metrics.py::question_metrics`; comparison summaries contain paired differences and timing, per-query runs contain rankings |
| Answer generation | `scripts/run_qasper_answer_generation.py`, `scripts/run_fiqa_answer_generation.py`; answer JSONL files contain context provenance, QASPER summaries contain EM/F1 |
| Validation | `tests/test_core.py`, `tests/test_fiqa.py`, `tests/test_fiqa_answers.py`; dataset inspection in `tests/test_fiqa_dataset.py` |

BM25 scoring, reciprocal rank fusion, cache validation, parent mapping, and the
evaluation orchestration are project code. Dense embeddings and exact vector
search reuse sentence-transformers/MiniLM and FAISS; dataset loading reuses
Hugging Face for QASPER and the official BEIR FiQA archive. LLM outputs are
produced through configured model services or Codex CLI. This update includes
substantial Codex assistance for the FiQA answer runner, regression tests, runner
fixes, and documentation. Tests use mocked generation; a passing test does not
verify generated answers or substitute for team review of outputs. Describe the
team's actual review and any other AI assistance in the report's AI Usage Statement.

## FiQA end-to-end QA and provenance

The FiQA answer and evaluation experiment is separate from QASPER. It uses the
four existing hybrid conditions and top-5 original documents. Retrieval covers
all 648 test queries; secondary QA uses the same 20 questions in every condition,
uniformly sampled without replacement with seed 42. The fixed sample is
`data/samples/fiqa_qa_20_seed42.json` and is independent of model results.

With the saved FiQA rankings in `results/fiqa_experiment/retrieval/`, run:

```bash
python scripts/run_fiqa_qa_experiment.py --workers 4
python scripts/summarize_fiqa_qa.py
```

If the detailed rankings are missing, restore them using the existing caches:

```bash
python scripts/run_fiqa_proposition_retrieval.py --model gpt-6-luna \
  --query-cache data/query_canonicalizations/fiqa_test.gpt-6-luna.jsonl \
  --query-model gpt-6-luna --out-dir results/fiqa_experiment/retrieval
```

On this Mac, setting `OMP_NUM_THREADS=1` avoids a native-library crash during
FiQA dense search. Public Hugging Face downloads can use
`HF_HUB_DISABLE_IMPLICIT_TOKEN=1` if a saved token has expired. Once the model
is cached, `HF_HUB_OFFLINE=1` avoids unnecessary network checks.

FiQA's qrels mark relevant documents; they do not provide curated reference
answer strings. EM and token F1 are therefore unavailable. The evaluator reports
explicitly labeled LLM-judged proxies: correctness relative to relevant documents
(0/1/2, normalized to 0/0.5/1), fully correct rate, faithfulness to retrieved
context, whether the answer addresses the question, supporting-citation coverage,
and abstention counts. Unassessable correctness cases have separate denominators. Explicit abstentions
receive zero correctness credit on assessable questions; raw judge outputs are
preserved for audit.
Gold documents are available only to the evaluator, never the answer generator.
The same-model judge and small QA sample limit what can be concluded; these
scores must not be described as official FiQA answer accuracy.

Every answer retains its question and retrieved document IDs/text. Evaluation
adds exact supporting quotes from those retrieved documents and an assessment
rationale. Unknown source IDs, reference-only citations, and quotes absent from
the cited text fail validation. This validates provenance mechanically;
logical entailment and correctness remain model assessments.

| Component | Implementation |
|---|---|
| Answer generation and resumable caches | `scripts/run_fiqa_answer_generation.py::run` |
| Judge prompt, structured response, exact citation validation | `ragsys/fiqa_evaluation.py::judge_prompt`, `generate_judgment`, `validate_judgment` |
| Answer assessment and proxy metrics | `scripts/evaluate_fiqa_answers.py::evaluate` |
| Four-condition execution | `scripts/run_fiqa_qa_experiment.py` |
| Coverage, metric and provenance checks; report artifacts | `scripts/summarize_fiqa_qa.py` |
| Regression tests | `tests/test_fiqa_answers.py`, `tests/test_fiqa_evaluation.py` |

Outputs are in `results/fiqa_qa/`: `summary.md` and `summary.json` for tables,
`examples.md` for answers with source quotes, per-condition summaries, and
`evidence.zip` for the complete generated/assessed answer records and retrieval
rankings. `manifest.json` records coverage and hashes. Raw model caches remain
local under ignored `data/answers/`; completed calls are reused after interruption.
Generation and evaluation call times include CLI/service overhead. CLI token
counts are not a billing breakdown and do not support a dollar-cost estimate.

These FiQA additions and their tests/documentation involved substantial Codex
assistance. Review the saved answers, quotes, and assessments before using them
in the report, and disclose that assistance in the report's AI Usage Statement.
