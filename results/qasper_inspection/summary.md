# QASPER paragraph length comparison

Lengths are whitespace-separated word counts, using the same method as FiQA.
QASPER uses nonempty full-text paragraphs, matching the repository loader;
abstracts, section headings, figures, and tables are excluded. Each paragraph is
counted once. All splits means train + dev + test, not a sampled evaluation subset.

| Dataset/unit | Units counted | Mean words | Median words | Maximum words |
|---|---:|---:|---:|---:|
| QASPER all paragraphs | 79,965 | 70.82 | 60 | 3,624 |
| QASPER train paragraphs | 46,882 | 70.31 | 59 | 2,501 |
| QASPER dev paragraphs | 13,266 | 73.05 | 63 | 1,132 |
| QASPER test paragraphs | 19,817 | 70.53 | 61 | 3,624 |
| FiQA documents | 57,638 | 132.90 | 90 | 2,973 |

FiQA statistics include its 38 empty document texts; QASPER empty paragraphs
are excluded to match retrieval chunk construction. Counts are words, not model tokens.

Sources: official QASPER v0.3 archives:
- https://qasper-dataset.s3.us-west-2.amazonaws.com/qasper-train-dev-v0.3.tgz
- https://qasper-dataset.s3.us-west-2.amazonaws.com/qasper-test-and-evaluator-v0.3.tgz

Archive SHA-256 checksums are recorded in `summary.json` and match the AllenAI
Hugging Face dataset metadata. FiQA values come from `results/fiqa_inspection/summary.json`.
