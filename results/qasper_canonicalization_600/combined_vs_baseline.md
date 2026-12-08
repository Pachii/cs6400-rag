QASPER: Combined (propositions, rewritten questions) minus Baseline (original paragraphs, original questions), paired on the same 539 questions.
Mean of the per-question differences with a normal-approximation 95% CI; * marks intervals that exclude 0. Same numbers as combined_vs_baseline.json.

| Retriever | Metric | Baseline | Combined | Difference | 95% CI | Difference (pp) | 95% CI (pp) |
|---|---|---|---|---|---|---|---|
| BM25 | Recall@5 | 0.592 | 0.560 | -0.0315 | [-0.0663, +0.0033] | -3.15 | [-6.63, +0.33] |
| BM25 | Recall@10 | 0.763 | 0.751 | -0.0116 | [-0.0401, +0.0169] | -1.16 | [-4.01, +1.69] |
| BM25 | MRR | 0.453 | 0.424 | -0.0289 | [-0.0578, +0.0001] | -2.89 | [-5.78, +0.01] |
| BM25 | nDCG@10 | 0.496 | 0.472 | -0.0236 | [-0.0475, +0.0003] | -2.36 | [-4.75, +0.03] |
| Dense | Recall@5 | 0.583 | 0.639 | +0.0561 * | [+0.0162, +0.0960] | +5.61 | [+1.62, +9.60] |
| Dense | Recall@10 | 0.739 | 0.805 | +0.0661 * | [+0.0324, +0.0998] | +6.61 | [+3.24, +9.98] |
| Dense | MRR | 0.465 | 0.502 | +0.0368 * | [+0.0041, +0.0696] | +3.68 | [+0.41, +6.96] |
| Dense | nDCG@10 | 0.496 | 0.543 | +0.0469 * | [+0.0190, +0.0747] | +4.69 | [+1.90, +7.47] |
| Hybrid | Recall@5 | 0.618 | 0.627 | +0.0093 | [-0.0275, +0.0461] | +0.93 | [-2.75, +4.61] |
| Hybrid | Recall@10 | 0.803 | 0.805 | +0.0015 | [-0.0289, +0.0320] | +0.15 | [-2.89, +3.20] |
| Hybrid | MRR | 0.492 | 0.498 | +0.0057 | [-0.0252, +0.0367] | +0.57 | [-2.52, +3.67] |
| Hybrid | nDCG@10 | 0.536 | 0.541 | +0.0045 | [-0.0211, +0.0300] | +0.45 | [-2.11, +3.00] |
