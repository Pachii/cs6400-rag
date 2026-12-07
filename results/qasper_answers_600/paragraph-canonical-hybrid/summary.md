QASPER answer generation

Split: test; questions: 600 (539 with text evidence; 61 without text evidence).
Retriever run: paragraph-canonical-hybrid.run.jsonl; top-k: 5; model: gpt-6-luna.

| Metric | Mean ± 95% CI |
|---|---:|
| ExactMatch | 0.153 ± 0.029 |
| TokenF1 | 0.354 ± 0.030 |
