# CS6400 RAG Project

This project tests two ideas for the retrieval step of a RAG pipeline. The first is to index short LLM-written propositions instead of the original paragraphs. The second is to rewrite the question before searching. We try both on QASPER (questions about research papers) and on FiQA (financial questions, from the BEIR benchmark), with BM25, a MiniLM dense retriever and a hybrid of the two.

The guide below follows the sections and tables of our report. For each section it lists the code that implements it and the result files the tables come from.

## Report to code

All paths start at the repository root. `file.py::name` means a function, class or constant inside that file.

### Section 2: System Architecture and Proposed Approach

**Propositions**

- `ragsys/propositions.py::_proposition_prompt` is the prompt that turns one paragraph into propositions. Its version is `propositions-v2`.
- `ragsys/propositions.py::CodexCliGenerator.generate` makes one Codex CLI call per paragraph and gets the propositions back as JSON.
- `ragsys/propositions.py::generate_for_papers` and `load_propositions_for_papers` save and load the propositions. Each one keeps the ID of the paragraph it came from, and a stopped run can be continued.
- `scripts/generate_propositions_parallel.py` runs that generator with many calls at once. This is what we used for both QASPER and FiQA.
- `scripts/generate_propositions.py` is the older version that makes one call at a time (QASPER only).

**Query rewriting**

- `ragsys/query_canonicalization.py::CANONICAL_QUERY_INSTRUCTIONS` is the rewrite prompt. Its version is `canonical-query-v2`.
- `ragsys/query_canonicalization.py::CodexCliCanonicalizer.canonicalize_question` makes one Codex CLI call per question.
- `ragsys/query_canonicalization.py::canonicalize_questions` and `load_canonical_questions` save and load the rewritten questions.
- `scripts/canonicalize_qasper_queries.py` and `scripts/canonicalize_fiqa_queries.py` rewrite the questions of each benchmark.
- The example in Table 1 is paper 1803.08419. Its propositions are in `data/propositions/qasper_test_600_seed42.gpt-6-luna.jsonl` and its rewritten question is in `data/query_canonicalizations/qasper_test_600_seed42.gpt-6-luna.jsonl`.

**Retrieval**

- `ragsys/retrievers.py::BM25` is our Okapi BM25 with k1=1.2 and b=0.75.
- `ragsys/text.py::tokenize` is the tokenizer BM25 uses. It lowercases, removes stopwords and applies Porter stemming.
- `ragsys/retrievers.py::DenseRetriever` and `SentenceEncoder` embed text with all-MiniLM-L6-v2, normalize the vectors and search them with an exact FAISS inner-product index.
- `ragsys/retrievers.py::HybridRRF` combines the BM25 and dense rankings with reciprocal rank fusion (k=60).
- `ragsys/proposition_retrieval.py::PropositionCorpus.from_paper` and `search_paragraphs` index the propositions of a QASPER paper and turn a ranked list of propositions into a ranked list of their source paragraphs, without duplicates.
- `scripts/run_fiqa_proposition_retrieval.py::search_parents` does the same for FiQA passages.

**Answer generation**

- `scripts/run_qasper_answer_generation.py::_answer_prompt` and `_generate_codex` give the model the original question and the top five retrieved original paragraphs. The model answers from those or says "Unanswerable".
- `scripts/run_fiqa_answer_generation.py::run` does the same for FiQA with the same prompt.

### Section 2: Implementation Details, and Section 3: Benchmarks

- `ragsys/qasper.py::load_split` loads a pinned QASPER revision, splits each paper into paragraphs and matches the evidence text to paragraph IDs.
- `ragsys/fiqa.py::load_split` loads BEIR FiQA (passages, questions and relevance labels). It downloads the data on first use.
- `scripts/make_sample.py` made `data/samples/qasper_test_600_seed42.json`, the fixed sample of 600 questions stratified by answer type (seed 42).
- `scripts/make_fiqa_sample.py` made `data/samples/fiqa_test_648_seed42.json`, the list of the 648 FiQA test questions.
- `docs/fiqa-processing.md` explains where FiQA is handled differently from QASPER.
- `tests/` has the unit tests for the retrievers, metrics, loaders and answer scripts.

### Section 3: Baselines (Tables 2 and 3)

- `scripts/run_qasper_retrieval.py` writes `results/qasper/summary.md`, which has the QASPER baseline table for BM25, dense and hybrid (Table 2).
- `scripts/run_fiqa_retrieval.py` writes `results/fiqa/summary.md`, the FiQA BM25 baseline.
- The FiQA baseline table for all three retrievers (Table 3) is the `paragraph-original-*` rows of `results/fiqa_propositions/summary.md`.

### Section 3: Metrics and Evaluation Methodology

- `ragsys/metrics.py::question_metrics` computes Recall@k, Hit@k, MRR and nDCG@k for one question. When a question has several annotators it keeps the best value.
- `ragsys/metrics.py::mean_ci` computes a mean with a normal-approximation 95% confidence interval. The paired differences use it too.
- `scripts/run_qasper_answer_generation.py::_answer_metrics` computes Exact Match and token F1 for answers.

### Section 4: Retrieval Quality (Tables 4, 5 and 6)

- `scripts/run_qasper_proposition_retrieval.py` writes `results/qasper_canonicalization_600/`.
  - `summary.md` has the QASPER table with the four configurations for each retriever (Table 4). It also has the paired differences, which is where the dense "Proposition only" gains table (Table 5) comes from.
  - `combined_vs_baseline.md` compares Combined with Baseline, with confidence intervals.
- `scripts/run_fiqa_proposition_retrieval.py` writes `results/fiqa_propositions/`.
  - `summary.md` has the FiQA table with the four configurations (Table 6).
  - `combined_vs_baseline.md` compares Combined with Baseline, with confidence intervals.
- Both runs read these generated files, which are stored in the repo:
  - `data/propositions/qasper_test_600_seed42.gpt-6-luna.jsonl`
  - `data/propositions/fiqa_corpus.gpt-6-luna.propositions-v2.jsonl.gz`
  - `data/query_canonicalizations/qasper_test_600_seed42.gpt-6-luna.jsonl`
  - `data/query_canonicalizations/fiqa_test.gpt-6-luna.jsonl`

### Section 4: End-to-End QA Accuracy and Provenance (Table 7)

QASPER

- `scripts/run_qasper_answer_generation.py` writes `results/qasper_answers_600/<configuration>/summary.md` with Exact Match and token F1 for each of the four hybrid configurations (Table 7). Every answer is saved with its paper ID and the IDs of the five paragraphs the model was given.

FiQA

FiQA has relevance labels but no reference answers, so Exact Match and F1 cannot be computed. We generated answers for 20 questions in each of the four hybrid configurations and had an LLM judge score them against the passages labeled relevant.

- `data/samples/fiqa_qa_20_seed42.json` is the fixed sample of 20 questions.
- `scripts/run_fiqa_answer_generation.py::run` generates the answers.
- `ragsys/fiqa_evaluation.py::judge_prompt`, `generate_judgment` and `validate_judgment` are the judge. It scores an answer and quotes the retrieved text that supports it. The quotes are checked against the retrieved passages.
- `scripts/evaluate_fiqa_answers.py::evaluate` runs the judge and computes the scores.
- `scripts/run_fiqa_qa_experiment.py` runs generation and judging for all four configurations.
- `scripts/summarize_fiqa_qa.py` checks the outputs and writes `results/fiqa_qa/`.
  - `summary.md` has the FiQA answer table.
  - `examples.md` has example answers next to their supporting quotes.
  - `evidence.zip` has all 80 answers with their retrieved passages and judgments.
- `results/fiqa_experiment/retrieval/summary.md` is the retrieval run those answers were generated from. It is a rerun of the FiQA comparison in Table 6 and gives the same scores.

### Section 4: System Performance (Tables 8 and 9)

- The search time table (Table 9) comes from the "Search ms/q" column of `results/qasper_canonicalization_600/summary.md` and `results/fiqa_propositions/summary.md`.
- The number of propositions is `n_propositions` in the two `summary.json` files.
- The calls, tokens and run time of proposition generation (Table 8) come from `scripts/generate_propositions_parallel.py --report`, which adds them up from the run logs. The logs are too big for the repo, so that command only works on the machine that ran the generation. The dollar figures apply public API prices to those token counts.

### Section 4: Analysis

- `results/qasper/summary.md` and `results/fiqa_propositions/summary.md` give the number of paragraphs and passages cut off by the dense encoder's limit of 256 word pieces. The first also has the baseline search times.

### Section 5: Design Evolution and Failed Attempts

- `results/statement_rewrite/README.md` covers the experiment where questions were rewritten as statements. It has the prompt, examples and the comparison with the question form.
- `results/qasper_full_test/summary.md` has the baselines on all 1,451 test questions (the milestone run).
- `results/qasper_dev_rrf_sweep/summary.md` has the sweep of the RRF constant on the dev split.

## What we wrote and what we reused

We wrote everything in `ragsys/`, `scripts/` and `tests/`. That includes BM25, reciprocal rank fusion, the tokenizer, the dataset loaders, the prompts, the code that saves and reloads generated text, the metrics and the experiment scripts.

We reused the following:

| Reused | Used for |
|---|---|
| `all-MiniLM-L6-v2` through Sentence Transformers | Dense embeddings |
| FAISS | Exact vector search |
| NLTK | Porter stemmer and stopword list |
| NumPy, Hugging Face Datasets, PyTorch | Array math, loading QASPER, running the encoder |
| GPT-6 Luna through the Codex CLI | Writing propositions, rewriting questions, generating and judging answers |
| QASPER and BEIR FiQA | Benchmark data and labels |

## How to run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q tests
```

The propositions and rewritten questions are already in the repo, so the retrieval tables can be rebuilt without calling an LLM.

```bash
# Baselines (Tables 2 and 3)
python scripts/run_qasper_retrieval.py
python scripts/run_fiqa_retrieval.py --methods bm25

# Four-way comparisons (Tables 4 to 6)
python scripts/run_qasper_proposition_retrieval.py \
  --cache data/propositions/qasper_test_600_seed42.gpt-6-luna.jsonl --model gpt-6-luna \
  --query-cache data/query_canonicalizations/qasper_test_600_seed42.gpt-6-luna.jsonl --query-model gpt-6-luna \
  --out-dir results/qasper_canonicalization_600
python scripts/run_fiqa_proposition_retrieval.py --model gpt-6-luna \
  --query-cache data/query_canonicalizations/fiqa_test.gpt-6-luna.jsonl --query-model gpt-6-luna
```

The steps below call the model. They need the Codex CLI, signed in with `codex login`. They skip whatever is already saved and only generate what is missing.

```bash
python scripts/generate_propositions_parallel.py --dataset qasper --model gpt-6-luna
python scripts/generate_propositions_parallel.py --dataset fiqa --model gpt-6-luna
python scripts/canonicalize_qasper_queries.py --backend codex --model gpt-6-luna
python scripts/canonicalize_fiqa_queries.py --backend codex --model gpt-6-luna

# QASPER answers (Table 7), once per configuration
python scripts/run_qasper_answer_generation.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --retrieval-run results/qasper_canonicalization_600/paragraph-original-hybrid.run.jsonl \
  --backend codex --model gpt-6-luna --top-k 5 \
  --out-dir results/qasper_answers_600/paragraph-original-hybrid

# FiQA answers and judging
python scripts/run_fiqa_proposition_retrieval.py --model gpt-6-luna \
  --query-cache data/query_canonicalizations/fiqa_test.gpt-6-luna.jsonl --query-model gpt-6-luna \
  --out-dir results/fiqa_experiment/retrieval
python scripts/run_fiqa_qa_experiment.py --workers 4
python scripts/summarize_fiqa_qa.py
```

The per-question files (`*.run.jsonl` and `*.answers.jsonl`) are not stored in Git because they are large. The commands above rebuild them. The `summary.md` and `summary.json` files are stored.
