FiQA test: proposition-vs-passage retrieval with original and canonicalized questions, 648 questions, 57638 passages (full corpus), 371439 propositions.
All results use the same questions and passage-level binary relevance labels. Mean ± 95% CI.

| Method | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 | Search ms/q |
|---|---|---|---|---|---|---|---|---|---|
| paragraph-original-bm25 | 0.118 ± 0.020 | 0.243 ± 0.027 | 0.317 ± 0.030 | 0.236 ± 0.033 | 0.407 ± 0.038 | 0.500 ± 0.039 | 0.324 ± 0.031 | 0.253 ± 0.025 | 3.44 |
| proposition-original-bm25 | 0.076 ± 0.017 | 0.166 ± 0.024 | 0.211 ± 0.026 | 0.145 ± 0.027 | 0.287 ± 0.035 | 0.350 ± 0.037 | 0.217 ± 0.027 | 0.166 ± 0.021 | 8.87 |
| paragraph-canonical-bm25 | 0.117 ± 0.020 | 0.230 ± 0.027 | 0.300 ± 0.029 | 0.224 ± 0.032 | 0.377 ± 0.037 | 0.477 ± 0.038 | 0.303 ± 0.031 | 0.240 ± 0.025 | 4.11 |
| proposition-canonical-bm25 | 0.065 ± 0.016 | 0.154 ± 0.023 | 0.195 ± 0.026 | 0.122 ± 0.025 | 0.270 ± 0.034 | 0.327 ± 0.036 | 0.194 ± 0.025 | 0.151 ± 0.021 | 10.44 |
| paragraph-original-dense | 0.171 ± 0.023 | 0.367 ± 0.030 | 0.441 ± 0.031 | 0.347 ± 0.037 | 0.573 ± 0.038 | 0.657 ± 0.037 | 0.454 ± 0.033 | 0.369 ± 0.027 | 8.04 |
| proposition-original-dense | 0.100 ± 0.019 | 0.246 ± 0.028 | 0.308 ± 0.029 | 0.205 ± 0.031 | 0.398 ± 0.038 | 0.492 ± 0.039 | 0.297 ± 0.029 | 0.238 ± 0.024 | 24.80 |
| paragraph-canonical-dense | 0.177 ± 0.023 | 0.355 ± 0.030 | 0.441 ± 0.031 | 0.358 ± 0.037 | 0.562 ± 0.038 | 0.648 ± 0.037 | 0.455 ± 0.033 | 0.368 ± 0.027 | 8.24 |
| proposition-canonical-dense | 0.102 ± 0.019 | 0.234 ± 0.027 | 0.300 ± 0.029 | 0.207 ± 0.031 | 0.390 ± 0.038 | 0.474 ± 0.038 | 0.296 ± 0.030 | 0.234 ± 0.024 | 22.94 |
| paragraph-original-hybrid | 0.182 ± 0.024 | 0.351 ± 0.030 | 0.437 ± 0.031 | 0.353 ± 0.037 | 0.560 ± 0.038 | 0.648 ± 0.037 | 0.452 ± 0.033 | 0.366 ± 0.027 | 14.94 |
| proposition-original-hybrid | 0.104 ± 0.019 | 0.243 ± 0.028 | 0.316 ± 0.030 | 0.205 ± 0.031 | 0.397 ± 0.038 | 0.486 ± 0.039 | 0.294 ± 0.029 | 0.241 ± 0.024 | 53.29 |
| paragraph-canonical-hybrid | 0.163 ± 0.023 | 0.336 ± 0.030 | 0.420 ± 0.031 | 0.319 ± 0.036 | 0.528 ± 0.038 | 0.625 ± 0.037 | 0.423 ± 0.032 | 0.346 ± 0.027 | 13.94 |
| proposition-canonical-hybrid | 0.093 ± 0.018 | 0.221 ± 0.026 | 0.289 ± 0.029 | 0.193 ± 0.030 | 0.378 ± 0.037 | 0.455 ± 0.038 | 0.285 ± 0.029 | 0.222 ± 0.023 | 40.73 |

Paired differences on the same questions (intervals excluding 0 indicate a difference under this normal-approximation CI):

| Comparison | R@1 | R@5 | R@10 | Hit@1 | Hit@5 | Hit@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| proposition-original-bm25 - paragraph-original-bm25 | -0.042 ± 0.020 | -0.077 ± 0.024 | -0.106 ± 0.025 | -0.091 ± 0.033 | -0.120 ± 0.034 | -0.150 ± 0.035 | -0.107 ± 0.027 | -0.087 ± 0.020 |
| paragraph-canonical-bm25 - paragraph-original-bm25 | -0.001 ± 0.018 | -0.013 ± 0.019 | -0.017 ± 0.021 | -0.012 ± 0.027 | -0.031 ± 0.030 | -0.023 ± 0.030 | -0.022 ± 0.022 | -0.013 ± 0.016 |
| proposition-canonical-bm25 - proposition-original-bm25 | -0.011 ± 0.013 | -0.012 ± 0.018 | -0.015 ± 0.018 | -0.023 ± 0.022 | -0.017 ± 0.028 | -0.023 ± 0.029 | -0.023 ± 0.018 | -0.015 ± 0.014 |
| proposition-canonical-bm25 - paragraph-canonical-bm25 | -0.052 ± 0.020 | -0.076 ± 0.024 | -0.104 ± 0.025 | -0.102 ± 0.032 | -0.106 ± 0.035 | -0.150 ± 0.036 | -0.109 ± 0.027 | -0.089 ± 0.020 |
| proposition-canonical-bm25 - paragraph-original-bm25 | -0.053 ± 0.021 | -0.089 ± 0.025 | -0.121 ± 0.027 | -0.114 ± 0.034 | -0.137 ± 0.037 | -0.173 ± 0.038 | -0.131 ± 0.029 | -0.102 ± 0.022 |
| proposition-original-dense - paragraph-original-dense | -0.071 ± 0.022 | -0.121 ± 0.027 | -0.134 ± 0.028 | -0.142 ± 0.036 | -0.174 ± 0.038 | -0.165 ± 0.038 | -0.157 ± 0.029 | -0.131 ± 0.023 |
| paragraph-canonical-dense - paragraph-original-dense | +0.005 ± 0.015 | -0.013 ± 0.016 | -0.001 ± 0.016 | +0.011 ± 0.025 | -0.011 ± 0.023 | -0.009 ± 0.022 | +0.001 ± 0.018 | -0.001 ± 0.012 |
| proposition-canonical-dense - proposition-original-dense | +0.002 ± 0.011 | -0.013 ± 0.017 | -0.008 ± 0.017 | +0.002 ± 0.021 | -0.008 ± 0.025 | -0.019 ± 0.024 | -0.001 ± 0.016 | -0.004 ± 0.011 |
| proposition-canonical-dense - paragraph-canonical-dense | -0.075 ± 0.023 | -0.121 ± 0.027 | -0.140 ± 0.029 | -0.151 ± 0.036 | -0.171 ± 0.038 | -0.174 ± 0.039 | -0.159 ± 0.030 | -0.134 ± 0.023 |
| proposition-canonical-dense - paragraph-original-dense | -0.069 ± 0.023 | -0.133 ± 0.027 | -0.141 ± 0.029 | -0.140 ± 0.037 | -0.182 ± 0.038 | -0.184 ± 0.039 | -0.158 ± 0.030 | -0.135 ± 0.023 |
| proposition-original-hybrid - paragraph-original-hybrid | -0.077 ± 0.022 | -0.108 ± 0.027 | -0.121 ± 0.027 | -0.148 ± 0.034 | -0.164 ± 0.037 | -0.162 ± 0.037 | -0.157 ± 0.028 | -0.125 ± 0.022 |
| paragraph-canonical-hybrid - paragraph-original-hybrid | -0.019 ± 0.018 | -0.015 ± 0.020 | -0.017 ± 0.019 | -0.034 ± 0.029 | -0.032 ± 0.028 | -0.023 ± 0.026 | -0.029 ± 0.021 | -0.019 ± 0.015 |
| proposition-canonical-hybrid - proposition-original-hybrid | -0.011 ± 0.016 | -0.022 ± 0.019 | -0.027 ± 0.018 | -0.012 ± 0.026 | -0.019 ± 0.027 | -0.031 ± 0.026 | -0.010 ± 0.020 | -0.018 ± 0.014 |
| proposition-canonical-hybrid - paragraph-canonical-hybrid | -0.070 ± 0.022 | -0.115 ± 0.027 | -0.131 ± 0.028 | -0.127 ± 0.036 | -0.150 ± 0.038 | -0.170 ± 0.038 | -0.138 ± 0.029 | -0.124 ± 0.022 |
| proposition-canonical-hybrid - paragraph-original-hybrid | -0.089 ± 0.023 | -0.130 ± 0.028 | -0.148 ± 0.029 | -0.160 ± 0.037 | -0.182 ± 0.038 | -0.193 ± 0.039 | -0.167 ± 0.030 | -0.143 ± 0.024 |

Proposition search depth: 1000 propositions per retriever; ranking depth: 100 passages. Dense encoder truncates at 256 word pieces: 11040/57638 passages and 17/371439 propositions affected.
