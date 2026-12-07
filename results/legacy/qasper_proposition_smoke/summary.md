QASPER test: proposition-vs-paragraph retrieval, 1 questions with text evidence (of 2 sampled), 1 papers, 6 source paragraphs, 33 propositions.
All results use the same questions and paragraph-level QASPER evidence labels. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| paragraph-bm25 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.250 ± 0.000 | 0.431 ± 0.000 | 0.34 |
| proposition-bm25 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.333 ± 0.000 | 0.500 ± 0.000 | 0.05 |

Paired proposition-minus-paragraph differences for the same retriever (intervals excluding 0 indicate a difference under this normal-approximation CI):

| Retriever | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| bm25 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.000 ± 0.000 | +0.083 ± 0.000 | +0.069 ± 0.000 |
