QASPER test: 539 questions with text evidence (of 600 sampled), 316 papers, 15105 paragraph chunks. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| bm25(k1=1.2,b=0.75) | 0.228 ± 0.033 | 0.592 ± 0.039 | 0.763 ± 0.033 | 0.280 ± 0.038 | 0.681 ± 0.039 | 0.829 ± 0.032 | 0.453 ± 0.031 | 0.496 ± 0.028 | 0.09 |
| dense(all-MiniLM-L6-v2) | 0.238 ± 0.034 | 0.583 ± 0.039 | 0.739 ± 0.034 | 0.299 ± 0.039 | 0.672 ± 0.040 | 0.811 ± 0.033 | 0.465 ± 0.032 | 0.496 ± 0.029 | 17.11 |
| rrf(k=60; bm25(k1=1.2,b=0.75) + dense(all-MiniLM-L6-v2)) | 0.258 ± 0.035 | 0.618 ± 0.038 | 0.803 ± 0.031 | 0.312 ± 0.039 | 0.705 ± 0.039 | 0.868 ± 0.029 | 0.492 ± 0.031 | 0.536 ± 0.028 | 13.58 |

Paired differences (same questions, mean ± 95% CI; an interval that excludes 0 is a significant difference):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| dense - bm25 | +0.010 ± 0.042 | -0.009 ± 0.044 | -0.024 ± 0.039 | +0.019 ± 0.049 | -0.009 ± 0.046 | -0.019 ± 0.039 | +0.012 ± 0.037 | -0.000 ± 0.032 |
| hybrid - bm25 | +0.030 ± 0.033 | +0.026 ± 0.033 | +0.040 ± 0.027 | +0.032 ± 0.039 | +0.024 ± 0.035 | +0.039 ± 0.027 | +0.039 ± 0.026 | +0.041 ± 0.020 |
| hybrid - dense | +0.021 ± 0.033 | +0.035 ± 0.031 | +0.064 ± 0.029 | +0.013 ± 0.038 | +0.033 ± 0.032 | +0.058 ± 0.030 | +0.027 ± 0.025 | +0.041 ± 0.021 |

Recall@5 by majority answer type ("none" = majority said unanswerable, but another annotator gave evidence):

| Method | extractive | abstractive | boolean | none |
|---|---|---|---|---|
| bm25(k1=1.2,b=0.75) | 0.597 (n=310) | 0.600 (n=129) | 0.626 (n=77) | 0.362 (n=23) |
| dense(all-MiniLM-L6-v2) | 0.586 (n=310) | 0.588 (n=129) | 0.593 (n=77) | 0.478 (n=23) |
| rrf(k=60; bm25(k1=1.2,b=0.75) + dense(all-MiniLM-L6-v2)) | 0.626 (n=310) | 0.617 (n=129) | 0.632 (n=77) | 0.471 (n=23) |

Dense encoder truncates input at 256 word pieces: 642/15105 paragraphs affected.
