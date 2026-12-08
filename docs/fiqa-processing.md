# FiQA processing: correspondence with QASPER

This implementation follows `ragsys/qasper.py`, `scripts/make_sample.py`, and
`scripts/run_qasper_retrieval.py`. The earlier FiQA planning document is historical
context, not the specification for these changes.

## Matching structure

| QASPER | FiQA counterpart |
|---|---|
| `ragsys/qasper.py`: dataclasses, `load_split()`, `by_qid()` | `ragsys/fiqa.py`: `Document`, `Question`, `Fiqa`, `load_split()`, `by_qid()` |
| `Paper.texts` exposes indexed paragraphs | `Fiqa.texts` exposes indexed original documents |
| `scripts/make_sample.py` saves fixed question IDs | `scripts/make_fiqa_sample.py` saves fixed question IDs |
| `scripts/run_qasper_retrieval.py` indexes, searches, scores, saves runs/summaries | `scripts/run_fiqa_retrieval.py` follows the same stages |

The FiQA runner imports the QASPER runner's retriever factory and table metrics,
so algorithms and their defaults stay identical. No QASPER behavior was changed.

## Required dataset differences

| Item | QASPER behavior | FiQA behavior and reason |
|---|---|---|
| Source/cache | Pinned Hugging Face Parquet release, cached by `datasets` | Official BEIR archive, checksum-checked on download/extraction; reused in ignored `data/fiqa/`. Uses the already downloaded local data without additional dependencies. |
| Document structure | Papers contain sectioned paragraph lists | Flat original corpus entries; one entry is one retrieval unit. No paragraph detection, new splitting, summaries, or propositions are introduced. |
| Preprocessing | Strip paragraph whitespace, exclude empty paragraphs | Strip document whitespace, retain empty documents to preserve original IDs and relevance denominators. |
| Corpus scope | A question's known paper only; reindex for each paper | Shared full corpus, indexed once per method for all queries. Sampling queries never restricts candidate documents. |
| IDs | Integer paragraph IDs local to a paper | String document IDs, with a stable corpus-position mapping for the retriever's integer result positions. Run files store `document_id`, not a fabricated `pid` or `paper_id`. |
| Split selection | Each split supplies papers and questions | Corpus is shared; train/dev/test qrels select questions from the queries file. Other splits' query text is not evaluated. |
| Gold labels | Evidence text matched to paragraphs, multiple annotators, reference answers | Query-document qrels provide one binary relevant-document set. IDs are validated directly; no evidence-string matching or answer references. |
| Empty evidence | Exclude questions without mapped text evidence | Exclude queries with no positive qrels. All 648 official test queries have positives, including a query whose gold set contains an empty document. |
| Sample | Default 600, proportionally stratified by answer type | Default entire split (648 test queries); optional uniform sample without replacement. No answer-type categories exist. Seed remains 42. |
| Aggregation | Overall and by answer type, maximum over annotators | Overall only, no answer-type breakdown. Pass a single relevant-document set to existing metric functions, so no annotator maximization occurs. |
| Diagnostics | Unmapped figure/header/other evidence counts | Counts of empty documents, positive qrels, empty relevant documents, and queries without positive qrels. |

All 38 empty documents are retained. In the official release, distinct empty
documents with positive judgments number 35 in train, 2 in dev, and 1 in test.
They are not automatically removed from rankings or gold sets. Their text cannot
provide ordinary lexical evidence; report this limitation rather than changing
the benchmark silently. Titles are present in the schema but all are empty in
this release, so the indexed text is the document's `text` field only.

The download is pinned by MD5 `17918ed23cd04fb15047f73e6c3bd9d9`, matching the
BEIR archive. Existing extracted files are reused; the inspection test separately
checks archive checksum and full-data consistency. IDs, duplicate qrels, missing
references, and non-binary scores fail validation rather than being silently
discarded. Scores 0 and 1 are accepted; the official positive qrels are all 1.

## Parameters intentionally unchanged

- BM25: `k1=1.2`, `b=0.75`, same stemming and stopword removal.
- Dense: `sentence-transformers/all-MiniLM-L6-v2`, normalized embeddings, exact
  FAISS inner-product search, same default encoder batch size and input limit.
- Hybrid: reciprocal rank fusion with `k=60` and component depth 100; supported
  `hybrid-k<N>` names retain their QASPER meaning.
- Metric cutoffs: `[1, 3, 5, 10]`; saved ranking depth: 100.
- Metrics and summaries: Recall, Hit, Precision, MRR, nDCG, with the same
  normal-approximation confidence intervals and paired method differences.
  Bootstrap intervals discussed separately have not been introduced here.
- Dense input is still truncated by the encoder. The runner records document
  truncation counts when a dense method runs, parallel to QASPER's paragraph
  truncation counts. It does not increase the model limit or split long inputs.

## Run

With project requirements installed and the virtual environment active:

```bash
python scripts/make_fiqa_sample.py --split test --seed 42
python scripts/run_fiqa_retrieval.py --methods bm25
python scripts/run_fiqa_retrieval.py --methods bm25 dense hybrid
python -m pytest -q tests
```

The first loader call downloads the official archive if required files are
missing. `--data-dir` selects an existing local dataset or download directory.
The default sample is `data/samples/fiqa_test_648_seed42.json`. Runs and summaries
go to `results/fiqa/`; per-query run files and raw datasets are ignored by Git.
For development, use `--split dev` when sampling and pass that sample to the
runner with `--sample`. Optional `--n` changes only the evaluated query subset.

## Interfaces prepared for later work

`Document.document_id` and `Question.relevant_ids` preserve the parent IDs future
proposition caches will need. The runner's `query_by_qid` override follows
QASPER's rewritten-query search interface, but no FiQA query-generation CLI is
added here.

Future proposition retrieval must map and deduplicate to original **document**
IDs before applying the result cutoff. Do not disguise FiQA documents as papers
with a known paper per query: unlike QASPER, a query has no known relevant title,
section, or document text available for rewriting. Existing research-paper
generation prompts and caches therefore need explicit adaptation before reuse.
FiQA supplies relevance judgments rather than reference answer strings, so
QASPER's answer Exact Match/token-F1 evaluation does not transfer directly.

Sources: [official BEIR data and format](https://github.com/beir-cellar/beir) and
[FiQA corpus schema](https://huggingface.co/datasets/BeIR/fiqa).

## Implemented extensions after baseline integration

The earlier “Interfaces prepared for later work” section describes the initial
baseline milestone. Proposition generation, query canonicalization, and the
four-way comparison are now implemented; see the README's FiQA sections.
`scripts/run_fiqa_proposition_retrieval.py` builds only the component indexes
required by `--methods`. A BM25-only run does not load MiniLM and marks dense
truncation as unmeasured. It otherwise preserves the existing ranking algorithm,
fixed proposition candidate depth, and evaluation settings.

`scripts/run_fiqa_answer_generation.py` adapts QASPER's answer backends to original
FiQA questions and retrieved original documents. It records supplied document
IDs/text and generation timing, with resumable content-bound caching. It does not
use relevance labels in the prompt. FiQA has no reference answers, so quantitative
EM/F1 is explicitly unavailable. The existing QASPER answer prompt and defaults
remain unchanged. Neither pipeline implements the proposal's iterative retrieval
loop; introducing it consistently is separate work, rather than a FiQA-specific
behavior change. Fixed top-k documents also do not guarantee equal token budgets.

## FiQA answer assessment

The completed FiQA QA experiment uses a fixed seed-42 uniform 20-query sample,
shared across all four hybrid conditions, for 80 generated and assessed answers.
The retrieval study remains the full 648-query test evaluation. Use
`scripts/run_fiqa_qa_experiment.py` and `scripts/summarize_fiqa_qa.py` to reproduce
the secondary QA study and package its evidence.

FiQA has no reference-answer EM/F1 targets. Instead,
`ragsys/fiqa_evaluation.py` judges answers against the qrel-relevant documents,
separately assessing support from the actually retrieved context. These are
explicitly labeled LLM-assessed proxies, with same-model bias and a small-sample
limitation. Relevant gold documents never enter generation prompts. Exact
supporting quotes and document IDs are mechanically validated against retrieved
text, and full original source records are retained for every answer.

The first judge rubric occasionally conflated reference disagreement with support
in the retrieved context. Validation exposed this distinction; prompt version
`fiqa-qrel-grounded-judge-v2` explicitly separates the two, and the final summaries
require that same version for every condition. Earlier assessment records are
retained in local caches for audit but are excluded from the final results.
