# FiQA end to end QA and provenance

Retrieval was evaluated on all 648 FiQA test queries against the complete 57,638-document corpus. Secondary answer generation and assessment use a fixed, uniformly sampled 20-query subset (seed 42), with identical queries across four hybrid conditions and five original documents per answer. The QA sample was selected independently of retrieval outcomes and generated answers. In the existing condition labels, paragraph means an original FiQA document, proposition means proposition indexing mapped back to original documents, and original/canonical denotes the retrieval query form. Generation always receives the original question and retrieved original document text.

## Answer assessment

FiQA supplies document relevance judgments, not reference answer strings. We therefore report exploratory LLM-judged proxies rather than Exact Match or token F1. The judge sees the original question, generated answer, retrieved documents, and qrel-relevant original documents. Gold documents are never supplied to answer generation. Both generator and judge use GPT-6 Luna. Correctness is 0 (incorrect or unjustified abstention), 1 (partially correct), or 2 (correct and sufficiently complete), relative to the relevant documents. Unassessable cases are excluded from correctness denominators and counted explicitly. Explicit abstentions receive zero correctness credit on assessable questions, even if the judge assigned partial credit; raw judgments are preserved for audit. QrelAnswerScore is the resulting correctness divided by two. Faithfulness assesses support in retrieved context, separately from correctness; an honest abstention can be faithful but incorrect.

| Condition | Assessed | QrelAnswerScore | Fully correct rate | Faithful rate | Addresses question rate | Supporting citation rate | Abstentions |
|---|---:|---:|---:|---:|---:|---:|---:|
| paragraph-original-hybrid | 20/20 | 0.550 | 0.500 | 1.000 | 0.600 | 0.600 | 8 |
| proposition-original-hybrid | 20/20 | 0.450 | 0.300 | 1.000 | 0.550 | 0.600 | 8 |
| paragraph-canonical-hybrid | 20/20 | 0.575 | 0.450 | 1.000 | 0.700 | 0.700 | 6 |
| proposition-canonical-hybrid | 20/20 | 0.450 | 0.200 | 0.950 | 0.650 | 0.700 | 6 |

The Assessed column gives the correctness denominator; other rates use all 20 answers. Full counts and normal-approximation 95% intervals are in each condition's summary.json. This 20-query QA study is exploratory; it does not establish population-level superiority.

## Retrieval on the complete test split

| Condition | Recall@5 | Recall@10 | nDCG@10 | Search ms/query |
|---|---:|---:|---:|---:|
| paragraph-original-bm25 | 0.243 | 0.317 | 0.253 | 2.82 |
| proposition-original-bm25 | 0.166 | 0.211 | 0.166 | 7.54 |
| paragraph-canonical-bm25 | 0.230 | 0.300 | 0.240 | 3.44 |
| proposition-canonical-bm25 | 0.154 | 0.195 | 0.151 | 8.45 |
| paragraph-original-dense | 0.367 | 0.441 | 0.369 | 16.60 |
| proposition-original-dense | 0.246 | 0.308 | 0.238 | 20.90 |
| paragraph-canonical-dense | 0.355 | 0.441 | 0.368 | 8.73 |
| proposition-canonical-dense | 0.234 | 0.300 | 0.234 | 20.17 |
| paragraph-original-hybrid | 0.351 | 0.437 | 0.366 | 11.19 |
| proposition-original-hybrid | 0.243 | 0.316 | 0.241 | 28.18 |
| paragraph-canonical-hybrid | 0.336 | 0.420 | 0.346 | 12.32 |
| proposition-canonical-hybrid | 0.221 | 0.289 | 0.222 | 30.60 |

## Observed results

The combined method minus the original-document/original-query hybrid has a paired QrelAnswerScore difference of -0.100 ± 0.135 (normal-approximation 95% interval, 20 commonly assessable questions). This small, LLM-assessed study is exploratory.

On the full retrieval test, nDCG@10 is 0.366 for the original hybrid and 0.222 for the combined method. Interpret the full retrieval test separately from the smaller QA study. High faithfulness does not establish high answer accuracy: an abstention may be faithful, and a supported answer may still omit relevant information.


## Generation and assessment time

| Condition | Generation mean seconds/answer | Assessment mean seconds/answer |
|---|---:|---:|
| paragraph-original-hybrid | 38.18 | 63.96 |
| proposition-original-hybrid | 57.17 | 67.83 |
| paragraph-canonical-hybrid | 43.78 | 52.38 |
| proposition-canonical-hybrid | 47.18 | 49.08 |

Call times include CLI startup, transport, retries and service delays, not just model inference. The means summarize stored per-answer call records, including reused checkpoints; they are not fresh-run wall times. Abandoned/failed attempts outside those retained records are not fully accounted for. Per-answer CLI token counts are retained when reported. They are not a billing breakdown, so no dollar cost is inferred. Retrieval indexing and search timings remain separate in the retrieval summary.

## Provenance and limitations

Every answer retains its original question, retrieval run, top-five original document IDs and exact source text. Each FiQA corpus entry is one retrieval chunk, so its document ID identifies both the chunk and original source document. The assessor identifies supporting retrieved-document IDs and exact quoted spans. IDs and quotes are checked against the retrieved corpus text; whitespace/capitalization formatting differences are aligned back to exact original spans, while reference-only citations and wording or punctuation mismatches are rejected. An answer with no supporting evidence retains its retrieved context and is explicitly identified rather than receiving fabricated citations.

Document relevance is a weaker supervision signal than reference-answer correctness. Relevant documents may be incomplete, outdated, or mutually inconsistent. Using the same model family for generation and assessment can introduce bias. Exact-quote validation confirms provenance, not logical entailment; support judgments remain model assessments. Equal top-k documents do not guarantee equal prompt token budgets. No iterative retrieval loop is used.

See examples.md for representative answers, source quotes, and assessment rationales. evidence.zip contains all 80 generated/assessed answers and the complete retrieval rankings. manifest.json records coverage and artifact hashes.
