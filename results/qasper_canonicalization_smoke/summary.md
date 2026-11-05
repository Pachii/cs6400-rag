QASPER test: proposition-vs-paragraph retrieval with original and canonicalized questions, 1 questions with text evidence (of 2 sampled), 1 papers, 6 source paragraphs, 33 propositions.
All results use the same questions and paragraph-level QASPER evidence labels. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| paragraph-original-bm25 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.250 ± 0.000 | 0.431 ± 0.000 | 0.10 |
| proposition-original-bm25 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.333 ± 0.000 | 0.500 ± 0.000 | 0.05 |
| paragraph-canonical-bm25 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.250 ± 0.000 | 0.431 ± 0.000 | 0.10 |
| proposition-canonical-bm25 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.200 ± 0.000 | 0.387 ± 0.000 | 0.06 |

Paired differences on the same questions (intervals excluding 0 indicate a difference under this normal-approximation CI):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| proposition-original-bm25 - paragraph-original-bm25 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.083 ± 0.000 | +0.069 ± 0.000 |
| paragraph-canonical-bm25 - paragraph-original-bm25 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 |
| proposition-canonical-bm25 - proposition-original-bm25 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | -0.133 ± 0.000 | -0.113 ± 0.000 |
| proposition-canonical-bm25 - paragraph-canonical-bm25 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | -0.050 ± 0.000 | -0.044 ± 0.000 |
