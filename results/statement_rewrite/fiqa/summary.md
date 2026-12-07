FiQA test: proposition-vs-passage retrieval with original and canonicalized questions, 648 questions, 57638 passages (full corpus), 371439 propositions.
All results use the same questions and passage-level binary relevance labels. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| paragraph-original-bm25 | 0.118 ± 0.020 | 0.243 ± 0.027 | 0.317 ± 0.030 | 0.236 ± 0.033 | 0.407 ± 0.038 | 0.500 ± 0.039 | 0.324 ± 0.031 | 0.253 ± 0.025 | 3.76 |
| proposition-original-bm25 | 0.076 ± 0.017 | 0.166 ± 0.024 | 0.211 ± 0.026 | 0.145 ± 0.027 | 0.287 ± 0.035 | 0.350 ± 0.037 | 0.217 ± 0.027 | 0.166 ± 0.021 | 8.48 |
| paragraph-canonical-bm25 | 0.107 ± 0.019 | 0.220 ± 0.027 | 0.288 ± 0.029 | 0.213 ± 0.032 | 0.364 ± 0.037 | 0.457 ± 0.038 | 0.292 ± 0.030 | 0.228 ± 0.024 | 2.96 |
| proposition-canonical-bm25 | 0.068 ± 0.016 | 0.159 ± 0.023 | 0.214 ± 0.026 | 0.134 ± 0.026 | 0.281 ± 0.035 | 0.355 ± 0.037 | 0.208 ± 0.026 | 0.161 ± 0.021 | 9.58 |
| paragraph-original-dense | 0.171 ± 0.023 | 0.367 ± 0.030 | 0.441 ± 0.031 | 0.347 ± 0.037 | 0.573 ± 0.038 | 0.657 ± 0.037 | 0.454 ± 0.033 | 0.369 ± 0.027 | 10.60 |
| proposition-original-dense | 0.100 ± 0.019 | 0.246 ± 0.028 | 0.308 ± 0.029 | 0.205 ± 0.031 | 0.398 ± 0.038 | 0.492 ± 0.039 | 0.297 ± 0.029 | 0.238 ± 0.024 | 30.85 |
| paragraph-canonical-dense | 0.148 ± 0.022 | 0.327 ± 0.030 | 0.396 ± 0.031 | 0.299 ± 0.035 | 0.511 ± 0.039 | 0.596 ± 0.038 | 0.400 ± 0.032 | 0.324 ± 0.027 | 9.87 |
| proposition-canonical-dense | 0.098 ± 0.018 | 0.226 ± 0.027 | 0.293 ± 0.029 | 0.208 ± 0.031 | 0.387 ± 0.038 | 0.466 ± 0.038 | 0.297 ± 0.030 | 0.230 ± 0.024 | 25.99 |
| paragraph-original-hybrid | 0.182 ± 0.024 | 0.351 ± 0.030 | 0.437 ± 0.031 | 0.353 ± 0.037 | 0.560 ± 0.038 | 0.648 ± 0.037 | 0.452 ± 0.033 | 0.366 ± 0.027 | 16.25 |
| proposition-original-hybrid | 0.104 ± 0.019 | 0.243 ± 0.028 | 0.316 ± 0.030 | 0.205 ± 0.031 | 0.397 ± 0.038 | 0.486 ± 0.039 | 0.294 ± 0.029 | 0.241 ± 0.024 | 41.15 |
| paragraph-canonical-hybrid | 0.161 ± 0.023 | 0.343 ± 0.030 | 0.416 ± 0.031 | 0.316 ± 0.036 | 0.548 ± 0.038 | 0.636 ± 0.037 | 0.420 ± 0.032 | 0.339 ± 0.026 | 13.30 |
| proposition-canonical-hybrid | 0.092 ± 0.018 | 0.221 ± 0.027 | 0.300 ± 0.029 | 0.190 ± 0.030 | 0.375 ± 0.037 | 0.481 ± 0.039 | 0.284 ± 0.029 | 0.228 ± 0.023 | 43.33 |

Paired differences on the same questions (intervals excluding 0 indicate a difference under this normal-approximation CI):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| proposition-original-bm25 - paragraph-original-bm25 | -0.042 ± 0.020 | -0.077 ± 0.024 | -0.106 ± 0.025 | -0.091 ± 0.033 | -0.120 ± 0.034 | -0.150 ± 0.035 | -0.107 ± 0.027 | -0.087 ± 0.020 |
| paragraph-canonical-bm25 - paragraph-original-bm25 | -0.011 ± 0.016 | -0.023 ± 0.019 | -0.029 ± 0.021 | -0.023 ± 0.026 | -0.043 ± 0.026 | -0.043 ± 0.029 | -0.032 ± 0.020 | -0.024 ± 0.015 |
| proposition-canonical-bm25 - proposition-original-bm25 | -0.007 ± 0.015 | -0.006 ± 0.016 | +0.004 ± 0.016 | -0.011 ± 0.022 | -0.006 ± 0.022 | +0.005 ± 0.025 | -0.009 ± 0.018 | -0.004 ± 0.013 |
| proposition-canonical-bm25 - paragraph-canonical-bm25 | -0.039 ± 0.019 | -0.061 ± 0.024 | -0.073 ± 0.027 | -0.079 ± 0.031 | -0.083 ± 0.034 | -0.102 ± 0.037 | -0.084 ± 0.026 | -0.067 ± 0.020 |
| proposition-original-dense - paragraph-original-dense | -0.071 ± 0.022 | -0.121 ± 0.027 | -0.134 ± 0.028 | -0.142 ± 0.036 | -0.174 ± 0.038 | -0.165 ± 0.038 | -0.157 ± 0.029 | -0.131 ± 0.023 |
| paragraph-canonical-dense - paragraph-original-dense | -0.023 ± 0.015 | -0.040 ± 0.019 | -0.046 ± 0.018 | -0.048 ± 0.026 | -0.062 ± 0.027 | -0.062 ± 0.027 | -0.055 ± 0.019 | -0.044 ± 0.014 |
| proposition-canonical-dense - proposition-original-dense | -0.002 ± 0.013 | -0.020 ± 0.017 | -0.014 ± 0.017 | +0.003 ± 0.022 | -0.011 ± 0.027 | -0.026 ± 0.025 | -0.000 ± 0.017 | -0.008 ± 0.012 |
| proposition-canonical-dense - paragraph-canonical-dense | -0.050 ± 0.021 | -0.101 ± 0.026 | -0.102 ± 0.027 | -0.091 ± 0.036 | -0.123 ± 0.037 | -0.130 ± 0.037 | -0.103 ± 0.029 | -0.095 ± 0.021 |
| proposition-original-hybrid - paragraph-original-hybrid | -0.077 ± 0.022 | -0.108 ± 0.027 | -0.121 ± 0.027 | -0.148 ± 0.034 | -0.164 ± 0.037 | -0.162 ± 0.037 | -0.157 ± 0.028 | -0.125 ± 0.022 |
| paragraph-canonical-hybrid - paragraph-original-hybrid | -0.021 ± 0.017 | -0.008 ± 0.019 | -0.021 ± 0.017 | -0.037 ± 0.029 | -0.012 ± 0.027 | -0.012 ± 0.025 | -0.032 ± 0.020 | -0.026 ± 0.014 |
| proposition-canonical-hybrid - proposition-original-hybrid | -0.012 ± 0.012 | -0.022 ± 0.017 | -0.016 ± 0.016 | -0.015 ± 0.021 | -0.022 ± 0.027 | -0.005 ± 0.024 | -0.010 ± 0.016 | -0.013 ± 0.011 |
| proposition-canonical-hybrid - paragraph-canonical-hybrid | -0.068 ± 0.022 | -0.123 ± 0.028 | -0.116 ± 0.027 | -0.127 ± 0.036 | -0.173 ± 0.040 | -0.154 ± 0.037 | -0.135 ± 0.028 | -0.112 ± 0.022 |

Proposition search depth: 1000 propositions per retriever; ranking depth: 100 passages. Dense encoder truncates at 256 word pieces: 11040/57638 passages and 17/371439 propositions affected.
