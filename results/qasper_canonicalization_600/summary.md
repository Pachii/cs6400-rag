QASPER test: proposition-vs-paragraph retrieval with original and canonicalized questions, 539 questions with text evidence (of 600 sampled), 316 papers, 15105 source paragraphs, 51915 propositions.
All results use the same questions and paragraph-level QASPER evidence labels. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| paragraph-original-bm25 | 0.228 ± 0.033 | 0.592 ± 0.039 | 0.763 ± 0.033 | 0.280 ± 0.038 | 0.681 ± 0.039 | 0.829 ± 0.032 | 0.453 ± 0.031 | 0.496 ± 0.028 | 0.02 |
| proposition-original-bm25 | 0.212 ± 0.032 | 0.553 ± 0.039 | 0.763 ± 0.033 | 0.263 ± 0.037 | 0.638 ± 0.041 | 0.839 ± 0.031 | 0.433 ± 0.031 | 0.480 ± 0.028 | 0.03 |
| paragraph-canonical-bm25 | 0.153 ± 0.029 | 0.460 ± 0.040 | 0.670 ± 0.037 | 0.187 ± 0.033 | 0.529 ± 0.042 | 0.731 ± 0.037 | 0.349 ± 0.029 | 0.395 ± 0.028 | 0.04 |
| proposition-canonical-bm25 | 0.133 ± 0.027 | 0.443 ± 0.039 | 0.650 ± 0.037 | 0.160 ± 0.031 | 0.516 ± 0.042 | 0.727 ± 0.038 | 0.324 ± 0.027 | 0.372 ± 0.027 | 0.06 |
| paragraph-original-dense | 0.238 ± 0.034 | 0.583 ± 0.039 | 0.739 ± 0.034 | 0.299 ± 0.039 | 0.672 ± 0.040 | 0.811 ± 0.033 | 0.465 ± 0.032 | 0.496 ± 0.029 | 6.53 |
| proposition-original-dense | 0.286 ± 0.036 | 0.641 ± 0.037 | 0.792 ± 0.032 | 0.351 ± 0.040 | 0.731 ± 0.037 | 0.853 ± 0.030 | 0.515 ± 0.032 | 0.548 ± 0.029 | 3.40 |
| paragraph-canonical-dense | 0.112 ± 0.025 | 0.382 ± 0.039 | 0.587 ± 0.039 | 0.154 ± 0.030 | 0.447 ± 0.042 | 0.657 ± 0.040 | 0.300 ± 0.028 | 0.331 ± 0.026 | 3.63 |
| proposition-canonical-dense | 0.116 ± 0.026 | 0.389 ± 0.039 | 0.596 ± 0.039 | 0.135 ± 0.029 | 0.453 ± 0.042 | 0.662 ± 0.040 | 0.289 ± 0.026 | 0.333 ± 0.027 | 3.85 |
| paragraph-original-hybrid | 0.258 ± 0.035 | 0.618 ± 0.038 | 0.803 ± 0.031 | 0.312 ± 0.039 | 0.705 ± 0.039 | 0.868 ± 0.029 | 0.492 ± 0.031 | 0.536 ± 0.028 | 4.42 |
| proposition-original-hybrid | 0.282 ± 0.036 | 0.635 ± 0.037 | 0.800 ± 0.031 | 0.347 ± 0.040 | 0.731 ± 0.037 | 0.870 ± 0.028 | 0.511 ± 0.032 | 0.545 ± 0.028 | 4.25 |
| paragraph-canonical-hybrid | 0.143 ± 0.028 | 0.420 ± 0.039 | 0.660 ± 0.038 | 0.176 ± 0.032 | 0.486 ± 0.042 | 0.716 ± 0.038 | 0.326 ± 0.028 | 0.375 ± 0.027 | 5.38 |
| proposition-canonical-hybrid | 0.123 ± 0.027 | 0.407 ± 0.039 | 0.632 ± 0.038 | 0.143 ± 0.030 | 0.468 ± 0.042 | 0.699 ± 0.039 | 0.301 ± 0.027 | 0.352 ± 0.027 | 4.30 |

Paired differences on the same questions (intervals excluding 0 indicate a difference under this normal-approximation CI):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| proposition-original-bm25 - paragraph-original-bm25 | -0.016 ± 0.034 | -0.039 ± 0.033 | +0.000 ± 0.026 | -0.017 ± 0.039 | -0.043 ± 0.035 | +0.009 ± 0.026 | -0.020 ± 0.027 | -0.016 ± 0.021 |
| paragraph-canonical-bm25 - paragraph-original-bm25 | -0.075 ± 0.037 | -0.132 ± 0.042 | -0.093 ± 0.037 | -0.093 ± 0.041 | -0.152 ± 0.044 | -0.098 ± 0.037 | -0.104 ± 0.031 | -0.101 ± 0.027 |
| proposition-canonical-bm25 - proposition-original-bm25 | -0.079 ± 0.034 | -0.110 ± 0.043 | -0.113 ± 0.036 | -0.104 ± 0.040 | -0.122 ± 0.046 | -0.111 ± 0.037 | -0.109 ± 0.031 | -0.108 ± 0.027 |
| proposition-canonical-bm25 - paragraph-canonical-bm25 | -0.020 ± 0.030 | -0.017 ± 0.036 | -0.020 ± 0.032 | -0.028 ± 0.036 | -0.013 ± 0.039 | -0.004 ± 0.035 | -0.025 ± 0.026 | -0.023 ± 0.022 |
| proposition-original-dense - paragraph-original-dense | +0.048 ± 0.041 | +0.058 ± 0.036 | +0.053 ± 0.030 | +0.052 ± 0.047 | +0.059 ± 0.038 | +0.043 ± 0.030 | +0.050 ± 0.034 | +0.052 ± 0.028 |
| paragraph-canonical-dense - paragraph-original-dense | -0.126 ± 0.036 | -0.201 ± 0.046 | -0.152 ± 0.045 | -0.145 ± 0.043 | -0.224 ± 0.049 | -0.154 ± 0.046 | -0.165 ± 0.035 | -0.165 ± 0.033 |
| proposition-canonical-dense - proposition-original-dense | -0.170 ± 0.041 | -0.251 ± 0.047 | -0.195 ± 0.043 | -0.215 ± 0.046 | -0.278 ± 0.050 | -0.191 ± 0.046 | -0.226 ± 0.038 | -0.214 ± 0.035 |
| proposition-canonical-dense - paragraph-canonical-dense | +0.004 ± 0.029 | +0.007 ± 0.035 | +0.010 ± 0.032 | -0.019 ± 0.034 | +0.006 ± 0.039 | +0.006 ± 0.034 | -0.011 ± 0.025 | +0.003 ± 0.021 |
| proposition-original-hybrid - paragraph-original-hybrid | +0.023 ± 0.039 | +0.017 ± 0.034 | -0.003 ± 0.027 | +0.035 ± 0.044 | +0.026 ± 0.036 | +0.002 ± 0.027 | +0.019 ± 0.031 | +0.009 ± 0.024 |
| paragraph-canonical-hybrid - paragraph-original-hybrid | -0.115 ± 0.039 | -0.198 ± 0.044 | -0.143 ± 0.039 | -0.135 ± 0.044 | -0.219 ± 0.047 | -0.152 ± 0.039 | -0.166 ± 0.035 | -0.162 ± 0.031 |
| proposition-canonical-hybrid - proposition-original-hybrid | -0.158 ± 0.041 | -0.228 ± 0.045 | -0.168 ± 0.040 | -0.204 ± 0.046 | -0.263 ± 0.048 | -0.171 ± 0.042 | -0.210 ± 0.037 | -0.193 ± 0.032 |
| proposition-canonical-hybrid - paragraph-canonical-hybrid | -0.020 ± 0.030 | -0.013 ± 0.035 | -0.028 ± 0.031 | -0.033 ± 0.035 | -0.019 ± 0.038 | -0.017 ± 0.033 | -0.025 ± 0.026 | -0.023 ± 0.021 |
