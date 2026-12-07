# BEIR FiQA corpus inspection

Source: [official BEIR archive](https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/fiqa.zip).
Archive MD5: `17918ed23cd04fb15047f73e6c3bd9d9`.

Documents: 57,638. Queries: 6,648.
Empty texts: 38. Nonempty titles: 0.

Lengths cover the original `text` field. Words are whitespace-separated units;
characters are Python Unicode string lengths. These are not model tokens.

| Unit | Mean | Median | Maximum | P90 | P95 | P99 |
|---|---:|---:|---:|---:|---:|---:|
| Words | 132.90 | 90.00 | 2,973.00 | 270.00 | 368.00 | 641.63 |
| Characters | 767.21 | 522.00 | 16,990.00 | 1,551.00 | 2,097.00 | 3,697.63 |

MiniLM word-piece counts and truncation rates have not been measured.

| Split | Queries | Relevance judgments |
|---|---:|---:|
| train | 5,500 | 14,166 |
| dev | 500 | 1,238 |
| test | 648 | 1,706 |

All validated relevance judgments have value 1. Tests cover archive checksum,
schema, ID uniqueness, qrel references, and query split separation.

Run `python tests/test_fiqa_dataset.py` to validate local data and regenerate these summaries.
