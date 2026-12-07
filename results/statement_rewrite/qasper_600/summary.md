QASPER test: proposition-vs-paragraph retrieval with original and canonicalized questions, 539 questions with text evidence (of 600 sampled), 316 papers, 15105 source paragraphs, 55320 propositions.
All results use the same questions and paragraph-level QASPER evidence labels. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| paragraph-original-bm25 | 0.228 ± 0.033 | 0.592 ± 0.039 | 0.763 ± 0.033 | 0.280 ± 0.038 | 0.681 ± 0.039 | 0.829 ± 0.032 | 0.453 ± 0.031 | 0.496 ± 0.028 | 0.06 |
| proposition-original-bm25 | 0.198 ± 0.032 | 0.551 ± 0.039 | 0.759 ± 0.033 | 0.249 ± 0.037 | 0.635 ± 0.041 | 0.833 ± 0.032 | 0.420 ± 0.030 | 0.469 ± 0.027 | 0.10 |
| paragraph-canonical-bm25 | 0.252 ± 0.035 | 0.610 ± 0.038 | 0.769 ± 0.033 | 0.304 ± 0.039 | 0.694 ± 0.039 | 0.827 ± 0.032 | 0.465 ± 0.032 | 0.507 ± 0.029 | 0.06 |
| proposition-canonical-bm25 | 0.215 ± 0.033 | 0.569 ± 0.039 | 0.761 ± 0.033 | 0.262 ± 0.037 | 0.651 ± 0.040 | 0.826 ± 0.032 | 0.430 ± 0.031 | 0.479 ± 0.028 | 0.10 |
| paragraph-original-dense | 0.238 ± 0.034 | 0.583 ± 0.039 | 0.739 ± 0.034 | 0.299 ± 0.039 | 0.672 ± 0.040 | 0.811 ± 0.033 | 0.465 ± 0.032 | 0.496 ± 0.029 | 5.44 |
| proposition-original-dense | 0.279 ± 0.036 | 0.649 ± 0.037 | 0.797 ± 0.031 | 0.340 ± 0.040 | 0.735 ± 0.037 | 0.861 ± 0.029 | 0.505 ± 0.032 | 0.541 ± 0.028 | 4.19 |
| paragraph-canonical-dense | 0.207 ± 0.032 | 0.555 ± 0.039 | 0.730 ± 0.035 | 0.258 ± 0.037 | 0.635 ± 0.041 | 0.801 ± 0.034 | 0.434 ± 0.031 | 0.473 ± 0.028 | 5.27 |
| proposition-canonical-dense | 0.254 ± 0.035 | 0.606 ± 0.039 | 0.792 ± 0.031 | 0.306 ± 0.039 | 0.686 ± 0.039 | 0.861 ± 0.029 | 0.478 ± 0.031 | 0.523 ± 0.028 | 4.56 |
| paragraph-original-hybrid | 0.258 ± 0.035 | 0.618 ± 0.038 | 0.803 ± 0.031 | 0.312 ± 0.039 | 0.705 ± 0.039 | 0.868 ± 0.029 | 0.492 ± 0.031 | 0.536 ± 0.028 | 5.27 |
| proposition-original-hybrid | 0.276 ± 0.036 | 0.634 ± 0.037 | 0.801 ± 0.031 | 0.334 ± 0.040 | 0.725 ± 0.038 | 0.872 ± 0.028 | 0.503 ± 0.032 | 0.541 ± 0.028 | 5.31 |
| paragraph-canonical-hybrid | 0.264 ± 0.035 | 0.619 ± 0.038 | 0.790 ± 0.032 | 0.330 ± 0.040 | 0.701 ± 0.039 | 0.850 ± 0.030 | 0.500 ± 0.032 | 0.535 ± 0.028 | 5.62 |
| proposition-canonical-hybrid | 0.261 ± 0.035 | 0.624 ± 0.038 | 0.793 ± 0.032 | 0.314 ± 0.039 | 0.712 ± 0.038 | 0.850 ± 0.030 | 0.484 ± 0.031 | 0.529 ± 0.029 | 5.51 |

Paired differences on the same questions (intervals excluding 0 indicate a difference under this normal-approximation CI):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| proposition-original-bm25 - paragraph-original-bm25 | -0.030 ± 0.034 | -0.041 ± 0.033 | -0.004 ± 0.024 | -0.032 ± 0.039 | -0.046 ± 0.034 | +0.004 ± 0.025 | -0.033 ± 0.027 | -0.027 ± 0.022 |
| paragraph-canonical-bm25 - paragraph-original-bm25 | +0.024 ± 0.029 | +0.018 ± 0.028 | +0.006 ± 0.023 | +0.024 ± 0.033 | +0.013 ± 0.029 | -0.002 ± 0.023 | +0.012 ± 0.022 | +0.011 ± 0.018 |
| proposition-canonical-bm25 - proposition-original-bm25 | +0.018 ± 0.023 | +0.018 ± 0.028 | +0.002 ± 0.024 | +0.013 ± 0.028 | +0.017 ± 0.029 | -0.007 ± 0.024 | +0.011 ± 0.021 | +0.010 ± 0.017 |
| proposition-canonical-bm25 - paragraph-canonical-bm25 | -0.037 ± 0.033 | -0.041 ± 0.035 | -0.008 ± 0.024 | -0.043 ± 0.037 | -0.043 ± 0.036 | -0.002 ± 0.025 | -0.034 ± 0.026 | -0.028 ± 0.021 |
| proposition-original-dense - paragraph-original-dense | +0.041 ± 0.040 | +0.066 ± 0.039 | +0.058 ± 0.033 | +0.041 ± 0.045 | +0.063 ± 0.041 | +0.050 ± 0.033 | +0.040 ± 0.032 | +0.045 ± 0.027 |
| paragraph-canonical-dense - paragraph-original-dense | -0.031 ± 0.023 | -0.028 ± 0.024 | -0.009 ± 0.020 | -0.041 ± 0.027 | -0.037 ± 0.026 | -0.009 ± 0.022 | -0.030 ± 0.018 | -0.023 ± 0.014 |
| proposition-canonical-dense - proposition-original-dense | -0.025 ± 0.024 | -0.043 ± 0.026 | -0.005 ± 0.021 | -0.033 ± 0.028 | -0.048 ± 0.028 | +0.000 ± 0.021 | -0.027 ± 0.017 | -0.018 ± 0.014 |
| proposition-canonical-dense - paragraph-canonical-dense | +0.048 ± 0.038 | +0.051 ± 0.038 | +0.061 ± 0.031 | +0.048 ± 0.044 | +0.052 ± 0.040 | +0.059 ± 0.030 | +0.043 ± 0.031 | +0.050 ± 0.025 |
| proposition-original-hybrid - paragraph-original-hybrid | +0.017 ± 0.039 | +0.016 ± 0.035 | -0.002 ± 0.028 | +0.022 ± 0.043 | +0.020 ± 0.038 | +0.004 ± 0.029 | +0.011 ± 0.030 | +0.005 ± 0.024 |
| paragraph-canonical-hybrid - paragraph-original-hybrid | +0.006 ± 0.028 | +0.001 ± 0.025 | -0.013 ± 0.021 | +0.019 ± 0.033 | -0.004 ± 0.026 | -0.019 ± 0.021 | +0.008 ± 0.021 | -0.002 ± 0.016 |
| proposition-canonical-hybrid - proposition-original-hybrid | -0.014 ± 0.026 | -0.010 ± 0.026 | -0.008 ± 0.021 | -0.020 ± 0.030 | -0.013 ± 0.027 | -0.022 ± 0.020 | -0.019 ± 0.020 | -0.013 ± 0.016 |
| proposition-canonical-hybrid - paragraph-canonical-hybrid | -0.003 ± 0.037 | +0.005 ± 0.035 | +0.003 ± 0.028 | -0.017 ± 0.043 | +0.011 ± 0.036 | +0.000 ± 0.029 | -0.016 ± 0.030 | -0.006 ± 0.024 |
