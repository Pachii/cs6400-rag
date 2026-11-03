# CS6400 RAG Project

## Setup

```bash
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install torch --index-url https://download.pytorch.org/whl/cu126
.venv/Scripts/python -m pip install -r requirements.txt
```
`ragsys/qasper.py` loads QASPER v0.3 from Hugging Face on first use and caches it in `~/.cache/huggingface` (no need to run it by itself)

## Run

```bash
.venv/Scripts/python scripts/make_sample.py --split test --n 600 --seed 42
.venv/Scripts/python scripts/run_qasper_retrieval.py --sample data/samples/qasper_test_600_seed42.json
.venv/Scripts/python -m pytest -q tests
```

`results/qasper_full_test/` holds the same run on all 1,451 test questions (`--n 1451`), for tighter confidence intervals.

Results go to `results/qasper/`: `summary.md` (main table), `summary.json` (all metrics, by answer type, 95% CIs, timing), and one `<method>.run.jsonl` per method with the top-100 ranked paragraphs for every question.

## File Structure

| File | Description |
|---|---|
| `ragsys/qasper.py` | Loads QASPER from Hugging Face and formats into papers, paragraph chunks, and questions; maps gold evidence strings to paragraph ids |
| `ragsys/text.py` | Standard BM25 tokenizer |
| `ragsys/retrievers.py` | BM25, dense retriever (MiniLM + FAISS), and RRF hybrid |
| `ragsys/metrics.py` | Recall@k, Hit@k, Precision@k, MRR, nDCG@k, each maxed over annotators, with 95% CIs |
| `scripts/make_sample.py` | Makes the fixed stratified evaluation sample |
| `scripts/run_qasper_retrieval.py` | Runs methods on the sample and writes run files and summaries |

