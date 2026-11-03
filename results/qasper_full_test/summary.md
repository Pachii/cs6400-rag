QASPER test: 1309 questions with text evidence (of 1451 sampled), 408 papers, 19510 paragraph chunks. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| bm25(k1=1.2,b=0.75) | 0.222 ± 0.021 | 0.589 ± 0.025 | 0.755 ± 0.021 | 0.279 ± 0.024 | 0.684 ± 0.025 | 0.836 ± 0.020 | 0.454 ± 0.020 | 0.493 ± 0.018 | 0.18 |
| dense(all-MiniLM-L6-v2) | 0.231 ± 0.021 | 0.587 ± 0.025 | 0.748 ± 0.021 | 0.296 ± 0.025 | 0.680 ± 0.025 | 0.827 ± 0.021 | 0.467 ± 0.020 | 0.499 ± 0.018 | 12.91 |
| rrf(k=60; bm25(k1=1.2,b=0.75) + dense(all-MiniLM-L6-v2)) | 0.265 ± 0.023 | 0.622 ± 0.024 | 0.801 ± 0.019 | 0.332 ± 0.026 | 0.715 ± 0.024 | 0.876 ± 0.018 | 0.506 ± 0.020 | 0.542 ± 0.018 | 14.55 |

Paired differences (same questions, mean ± 95% CI; an interval that excludes 0 is a significant difference):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| dense - bm25 | +0.010 ± 0.026 | -0.002 ± 0.028 | -0.007 ± 0.025 | +0.018 ± 0.030 | -0.004 ± 0.030 | -0.009 ± 0.025 | +0.013 ± 0.023 | +0.006 ± 0.020 |
| hybrid - bm25 | +0.043 ± 0.020 | +0.033 ± 0.021 | +0.046 ± 0.017 | +0.053 ± 0.024 | +0.031 ± 0.022 | +0.040 ± 0.018 | +0.052 ± 0.016 | +0.049 ± 0.013 |
| hybrid - dense | +0.033 ± 0.020 | +0.035 ± 0.021 | +0.053 ± 0.019 | +0.035 ± 0.024 | +0.035 ± 0.022 | +0.050 ± 0.019 | +0.039 ± 0.016 | +0.042 ± 0.013 |

Recall@5 by majority answer type ("none" = majority said unanswerable, but another annotator gave evidence):

| Method | extractive | abstractive | boolean | none |
|---|---|---|---|---|
| bm25(k1=1.2,b=0.75) | 0.590 (n=748) | 0.584 (n=321) | 0.644 (n=193) | 0.394 (n=47) |
| dense(all-MiniLM-L6-v2) | 0.567 (n=748) | 0.635 (n=321) | 0.627 (n=193) | 0.420 (n=47) |
| rrf(k=60; bm25(k1=1.2,b=0.75) + dense(all-MiniLM-L6-v2)) | 0.619 (n=748) | 0.638 (n=321) | 0.651 (n=193) | 0.440 (n=47) |

Dense encoder truncates input at 256 word pieces: 827/19510 paragraphs affected.
