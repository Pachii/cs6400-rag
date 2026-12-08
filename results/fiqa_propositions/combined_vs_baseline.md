FiQA: Combined (propositions, rewritten questions) minus Baseline (original passages, original questions), paired on the same 648 questions.
Mean of the per-question differences with a normal-approximation 95% CI; * marks intervals that exclude 0. Same numbers as combined_vs_baseline.json.

| Retriever | Metric | Baseline | Combined | Difference | 95% CI | Difference (pp) | 95% CI (pp) |
|---|---|---|---|---|---|---|---|
| BM25 | Recall@5 | 0.243 | 0.154 | -0.0893 * | [-0.1143, -0.0643] | -8.93 | [-11.43, -6.43] |
| BM25 | Recall@10 | 0.317 | 0.195 | -0.1214 * | [-0.1484, -0.0945] | -12.14 | [-14.84, -9.45] |
| BM25 | MRR | 0.324 | 0.194 | -0.1306 * | [-0.1595, -0.1018] | -13.06 | [-15.95, -10.18] |
| BM25 | nDCG@10 | 0.253 | 0.151 | -0.1018 * | [-0.1235, -0.0801] | -10.18 | [-12.35, -8.01] |
| Dense | Recall@5 | 0.367 | 0.234 | -0.1333 * | [-0.1602, -0.1064] | -13.33 | [-16.02, -10.64] |
| Dense | Recall@10 | 0.441 | 0.300 | -0.1413 * | [-0.1700, -0.1126] | -14.13 | [-17.00, -11.26] |
| Dense | MRR | 0.454 | 0.296 | -0.1582 * | [-0.1884, -0.1280] | -15.82 | [-18.84, -12.80] |
| Dense | nDCG@10 | 0.369 | 0.234 | -0.1351 * | [-0.1582, -0.1119] | -13.51 | [-15.82, -11.19] |
| Hybrid | Recall@5 | 0.351 | 0.221 | -0.1302 * | [-0.1578, -0.1027] | -13.02 | [-15.78, -10.27] |
| Hybrid | Recall@10 | 0.437 | 0.289 | -0.1483 * | [-0.1776, -0.1190] | -14.83 | [-17.76, -11.90] |
| Hybrid | MRR | 0.452 | 0.285 | -0.1670 * | [-0.1968, -0.1372] | -16.70 | [-19.68, -13.72] |
| Hybrid | nDCG@10 | 0.366 | 0.222 | -0.1434 * | [-0.1669, -0.1199] | -14.34 | [-16.69, -11.99] |
