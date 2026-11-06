# FiQA preparation

Historical preparation notes. The implemented behavior and all differences from
QASPER are now documented in [FiQA processing](fiqa-processing.md); that document
supersedes the planned baseline steps below.

Status: the dataset is downloaded to ignored `data/fiqa/`, and a standalone
inspection test is available at `tests/test_fiqa_dataset.py`. Retrieval and
canonicalization integration remain planned; no FiQA model calls have been made.

## Starting point

The `justin-fiqa` branch now includes Andy's proposition-generation and
query-rewriting code (`4589794`) and Suraj's QASPER answer-generation addition
(`fc7844c`). The FiQA integration can reuse these modules where their assumptions
are not QASPER-specific.

Reusable components are BM25, MiniLM dense retrieval, hybrid reciprocal rank
fusion, and the binary relevance metric functions in `ragsys/metrics.py`.
The QASPER runner's per-paper search loop and maximum-over-annotators evaluation
are dataset-specific and must not be copied unchanged.

## First investigation: document lengths

The pending analysis request is:

> Find details on FiQA's documents, including average, median, and maximum length.

The complete corpus has now been inspected. Run `python3 tests/test_fiqa_dataset.py`
to reproduce the checks and regenerate `results/fiqa_inspection/summary.md` and
`summary.json`. The archive matches BEIR's published MD5 checksum.

There are 57,638 documents: mean 132.90 words, median 90, maximum 2,973. There are
38 empty text fields and no populated titles. The report includes character
lengths, upper percentiles, split sizes, and previews of the longest documents.
Model word-piece lengths and truncation rates remain unmeasured. Decide how to
handle the empty entries before indexing without silently dropping judged IDs.
Do not substitute word counts for tokenizer measurements.

The analysis checklist (word-piece measurements remain pending):

- Document count, empty text count, and whether titles are present.
- Mean, median, maximum, and 90th/95th/99th percentiles of character counts and
  whitespace-separated word counts (`len(text.split())`).
- The same statistics for MiniLM word-piece counts before truncation, including
  special tokens, using the actual encoder tokenizer and model revision.
- Count and percentage exceeding the encoder's actual `max_seq_length`.
- IDs and short examples of the longest entries, to inspect whether length comes
  from multiple paragraphs, quotations, lists, or another source.

Measure document `text` separately from any eventual title-plus-text indexing
representation. Label every unit clearly: words, word pieces, and characters are
different measurements. Do not describe generated propositions as existing FiQA
paragraph annotations.

## Dataset and evaluation contract

BEIR supplies a corpus, queries, and query-document relevance judgments (qrels).
Corpus entries have `_id`, `title`, and `text`; qrels identify relevant original
documents, not evidence paragraphs inside research papers.

- Use the entire shared corpus for every query, including non-relevant documents.
  Never restrict candidates to the query's known relevant documents.
- Target the proposal's full 648-query test evaluation; verify this against the
  pinned release. Tune choices on development data rather than test outcomes.
- Keep original document and query IDs as strings. Retrievers return integer
  positions, so maintain an explicit position-to-document-ID mapping.
- Validate unique IDs, referenced corpus/query IDs, qrel score values, and query
  coverage. Document any empty-text handling and retain judged document IDs.
- Report document-level nDCG@10, Recall@5, and Recall@10, macro-averaged over the
  evaluated queries. For binary judgments, one relevant-document set per query
  suffices; there is no QASPER-style maximum across annotators. If the release
  contains graded judgments, retain grades and use graded nDCG instead.
- Check metric agreement against the BEIR evaluator on a small fixed ranking
  fixture when implementation begins.

## Initial retrieval design

Start by treating each provided document as one baseline retrieval unit, subject
to the length investigation. Index the corpus once per method and reuse it across
queries. Use the same source documents and preprocessing policy for BM25 and dense
baselines, and explicitly report dense truncation.

For the proposed method, generate propositions from document text and retain each
proposition's original document ID. If long documents need smaller generation
inputs, preserve that parent ID through all intermediate chunks. Map ranked
propositions back to unique original documents before evaluation. Define the
document aggregation rule and retrieve enough candidates to avoid filling top-k
with repeated hits from the same parent.

Retain the four experimental conditions: original documents/original queries,
propositions/original queries, original documents/rewritten queries, and
propositions/rewritten queries. Define a shared canonical form explicitly before
claiming that an experiment tests shared syntax. Query rewrites must use only
information available at query time; never supply the title or contents of a gold
document identified through qrels.

Additional document splitting remains an open decision, not a requirement of
FiQA's format. Equal top-k document cutoffs define the retrieval comparison;
they do not imply equal prompt token budgets.

## Suggested implementation sequence

1. Pin the data source and run the document-length analysis above.
2. Add and validate the loader and document-ID mapping.
3. Run BM25 on a small query subset against the full corpus, then the full test
   evaluation; add dense and hybrid runs using the same corpus.
4. Integrate proposition/query caches and the four comparison conditions.
5. Report indexing time separately from search time; record generation and query
   rewrite time and token usage separately so cached search latency is clear.

Generated corpora, model outputs, and indexes should live in ignored cache paths;
keep lightweight summaries and reproducibility metadata in results. Reuse valid
generation outputs across runs and reject incomplete or mismatched caches.

## Sources

- [BEIR FiQA dataset and schema](https://huggingface.co/datasets/BeIR/fiqa)
- [BEIR repository, data format, and evaluation examples](https://github.com/beir-cellar/beir)
- [BEIR dataset inventory and download links](https://github.com/beir-cellar/beir/wiki/Datasets-available)
