QASPER test: proposition-vs-paragraph retrieval with original and canonicalized questions, 539 questions with text evidence (of 600 sampled), 316 papers, 15105 source paragraphs, 55320 propositions.
All results use the same questions and paragraph-level QASPER evidence labels. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| paragraph-original-bm25 | 0.228 ± 0.033 | 0.592 ± 0.039 | 0.763 ± 0.033 | 0.280 ± 0.038 | 0.681 ± 0.039 | 0.829 ± 0.032 | 0.453 ± 0.031 | 0.496 ± 0.028 | 0.06 |
| proposition-original-bm25 | 0.198 ± 0.032 | 0.551 ± 0.039 | 0.759 ± 0.033 | 0.249 ± 0.037 | 0.635 ± 0.041 | 0.833 ± 0.032 | 0.420 ± 0.030 | 0.469 ± 0.027 | 0.10 |
| paragraph-canonical-bm25 | 0.222 ± 0.034 | 0.564 ± 0.039 | 0.766 ± 0.033 | 0.269 ± 0.037 | 0.644 ± 0.040 | 0.829 ± 0.032 | 0.442 ± 0.031 | 0.487 ± 0.028 | 0.08 |
| proposition-canonical-bm25 | 0.209 ± 0.032 | 0.560 ± 0.039 | 0.751 ± 0.034 | 0.256 ± 0.037 | 0.636 ± 0.041 | 0.822 ± 0.032 | 0.424 ± 0.031 | 0.472 ± 0.028 | 0.11 |
| paragraph-original-dense | 0.238 ± 0.034 | 0.583 ± 0.039 | 0.739 ± 0.034 | 0.299 ± 0.039 | 0.672 ± 0.040 | 0.811 ± 0.033 | 0.465 ± 0.032 | 0.496 ± 0.029 | 4.77 |
| proposition-original-dense | 0.279 ± 0.036 | 0.649 ± 0.037 | 0.797 ± 0.031 | 0.340 ± 0.040 | 0.735 ± 0.037 | 0.861 ± 0.029 | 0.505 ± 0.032 | 0.541 ± 0.028 | 4.60 |
| paragraph-canonical-dense | 0.228 ± 0.033 | 0.578 ± 0.039 | 0.743 ± 0.034 | 0.286 ± 0.038 | 0.660 ± 0.040 | 0.818 ± 0.033 | 0.454 ± 0.031 | 0.491 ± 0.029 | 4.65 |
| proposition-canonical-dense | 0.276 ± 0.036 | 0.639 ± 0.038 | 0.805 ± 0.030 | 0.336 ± 0.040 | 0.720 ± 0.038 | 0.868 ± 0.029 | 0.502 ± 0.032 | 0.543 ± 0.028 | 4.61 |
| paragraph-original-hybrid | 0.258 ± 0.035 | 0.618 ± 0.038 | 0.803 ± 0.031 | 0.312 ± 0.039 | 0.705 ± 0.039 | 0.868 ± 0.029 | 0.492 ± 0.031 | 0.536 ± 0.028 | 4.79 |
| proposition-original-hybrid | 0.276 ± 0.036 | 0.634 ± 0.037 | 0.801 ± 0.031 | 0.334 ± 0.040 | 0.725 ± 0.038 | 0.872 ± 0.028 | 0.503 ± 0.032 | 0.541 ± 0.028 | 4.83 |
| paragraph-canonical-hybrid | 0.262 ± 0.035 | 0.624 ± 0.038 | 0.791 ± 0.031 | 0.321 ± 0.039 | 0.707 ± 0.038 | 0.857 ± 0.030 | 0.496 ± 0.031 | 0.534 ± 0.028 | 4.89 |
| proposition-canonical-hybrid | 0.271 ± 0.036 | 0.627 ± 0.038 | 0.805 ± 0.031 | 0.325 ± 0.040 | 0.712 ± 0.038 | 0.868 ± 0.029 | 0.498 ± 0.032 | 0.541 ± 0.028 | 4.90 |

Paired differences on the same questions (intervals excluding 0 indicate a difference under this normal-approximation CI):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| proposition-original-bm25 - paragraph-original-bm25 | -0.030 ± 0.034 | -0.041 ± 0.033 | -0.004 ± 0.024 | -0.032 ± 0.039 | -0.046 ± 0.034 | +0.004 ± 0.025 | -0.033 ± 0.027 | -0.027 ± 0.022 |
| paragraph-canonical-bm25 - paragraph-original-bm25 | -0.006 ± 0.026 | -0.027 ± 0.023 | +0.003 ± 0.020 | -0.011 ± 0.031 | -0.037 ± 0.026 | +0.000 ± 0.019 | -0.010 ± 0.020 | -0.009 ± 0.016 |
| proposition-canonical-bm25 - proposition-original-bm25 | +0.011 ± 0.023 | +0.009 ± 0.026 | -0.008 ± 0.018 | +0.007 ± 0.027 | +0.002 ± 0.029 | -0.011 ± 0.019 | +0.004 ± 0.018 | +0.003 ± 0.015 |
| proposition-canonical-bm25 - paragraph-canonical-bm25 | -0.014 ± 0.033 | -0.004 ± 0.033 | -0.015 ± 0.026 | -0.013 ± 0.037 | -0.007 ± 0.036 | -0.007 ± 0.028 | -0.018 ± 0.026 | -0.015 ± 0.021 |
| proposition-canonical-bm25 - paragraph-original-bm25 | -0.019 ± 0.036 | -0.032 ± 0.035 | -0.012 ± 0.029 | -0.024 ± 0.040 | -0.045 ± 0.037 | -0.007 ± 0.030 | -0.029 ± 0.029 | -0.024 ± 0.024 |
| proposition-original-dense - paragraph-original-dense | +0.041 ± 0.040 | +0.066 ± 0.039 | +0.058 ± 0.033 | +0.041 ± 0.045 | +0.063 ± 0.041 | +0.050 ± 0.033 | +0.040 ± 0.032 | +0.045 ± 0.027 |
| paragraph-canonical-dense - paragraph-original-dense | -0.010 ± 0.020 | -0.005 ± 0.023 | +0.004 ± 0.019 | -0.013 ± 0.023 | -0.011 ± 0.025 | +0.007 ± 0.018 | -0.010 ± 0.015 | -0.005 ± 0.012 |
| proposition-canonical-dense - proposition-original-dense | -0.003 ± 0.022 | -0.010 ± 0.022 | +0.008 ± 0.019 | -0.004 ± 0.024 | -0.015 ± 0.024 | +0.007 ± 0.020 | -0.003 ± 0.015 | +0.001 ± 0.013 |
| proposition-canonical-dense - paragraph-canonical-dense | +0.048 ± 0.038 | +0.061 ± 0.039 | +0.062 ± 0.033 | +0.050 ± 0.044 | +0.059 ± 0.042 | +0.050 ± 0.033 | +0.047 ± 0.032 | +0.052 ± 0.027 |
| proposition-canonical-dense - paragraph-original-dense | +0.038 ± 0.040 | +0.056 ± 0.040 | +0.066 ± 0.034 | +0.037 ± 0.045 | +0.048 ± 0.042 | +0.058 ± 0.034 | +0.037 ± 0.033 | +0.047 ± 0.028 |
| proposition-original-hybrid - paragraph-original-hybrid | +0.017 ± 0.039 | +0.016 ± 0.035 | -0.002 ± 0.028 | +0.022 ± 0.043 | +0.020 ± 0.038 | +0.004 ± 0.029 | +0.011 ± 0.030 | +0.005 ± 0.024 |
| paragraph-canonical-hybrid - paragraph-original-hybrid | +0.003 ± 0.026 | +0.006 ± 0.019 | -0.013 ± 0.018 | +0.009 ± 0.029 | +0.002 ± 0.020 | -0.011 ± 0.017 | +0.005 ± 0.018 | -0.002 ± 0.014 |
| proposition-canonical-hybrid - proposition-original-hybrid | -0.004 ± 0.027 | -0.007 ± 0.022 | +0.004 ± 0.017 | -0.009 ± 0.029 | -0.013 ± 0.024 | -0.004 ± 0.017 | -0.006 ± 0.019 | -0.001 ± 0.015 |
| proposition-canonical-hybrid - paragraph-canonical-hybrid | +0.009 ± 0.038 | +0.004 ± 0.036 | +0.014 ± 0.029 | +0.004 ± 0.043 | +0.006 ± 0.039 | +0.011 ± 0.029 | +0.001 ± 0.029 | +0.007 ± 0.024 |
| proposition-canonical-hybrid - paragraph-original-hybrid | +0.013 ± 0.039 | +0.009 ± 0.037 | +0.002 ± 0.030 | +0.013 ± 0.044 | +0.007 ± 0.039 | +0.000 ± 0.030 | +0.006 ± 0.031 | +0.004 ± 0.026 |
