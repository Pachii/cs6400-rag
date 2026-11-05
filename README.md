# CS6400 RAG Project

## Setup

Create and activate a virtual environment:

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

```powershell
# Windows PowerShell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The retrieval and proposition-generation scripts run on CPU; a CUDA-specific PyTorch install is optional and only relevant to supported NVIDIA GPU environments.

`ragsys/qasper.py` loads QASPER v0.3 from Hugging Face on first use and caches it in `~/.cache/huggingface`. The MiniLM model used by dense retrieval is also downloaded and cached by its model library on first use. Neither cache is stored in `.venv`.

## Baseline Retrieval

With the virtual environment active:

```bash
python scripts/make_sample.py --split test --n 600 --seed 42
python scripts/run_qasper_retrieval.py --sample data/samples/qasper_test_600_seed42.json
python -m pytest -q tests
```

The runner compares BM25, MiniLM dense retrieval, and their reciprocal-rank-fusion hybrid. These baseline runs do not call a generative LLM.

`results/qasper_full_test/` holds a run on all 1,451 test questions (`--n 1451`), for tighter confidence intervals. Results from the default run go to `results/qasper/`: `summary.md` (main table), `summary.json` (all metrics, by answer type, 95% confidence intervals, and timing), and one `<method>.run.jsonl` per method with the top-100 ranked paragraphs for every question.

## Proposition Generation (LLM)

The baseline retrieval runs do not call a generative LLM. This separate, opt-in step turns each paragraph from papers referenced in a QASPER sample into self-contained propositions and stores them in a resumable JSONL cache. It uses an OpenAI-compatible Chat Completions endpoint, such as a local Ollama server or a hosted provider; no endpoint is contacted until this script is run.

For local Ollama, install/start Ollama, pull a chat model, and make sure its local server is running. For example:

```bash
# One-time model download; Ollama's app may start the server automatically.
ollama pull qwen2.5-coder:7b

# From the project root, with the Python virtual environment active:
python scripts/generate_propositions.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --base-url http://localhost:11434/v1 \
  --model qwen2.5-coder:7b \
  --max-new-paragraphs 5
```

`--max-new-paragraphs 5` limits this run to five *uncached* paragraphs. Remove that option to process all remaining paragraphs. The sample selects questions, then the script processes every paragraph from every paper referenced by those questions, so a 600-question sample can involve many thousands of paragraphs and model calls.

The default cache path is `data/propositions/<sample>.<model>.jsonl`. Each completed paragraph is checkpointed immediately; reruns reuse records only when source text, paper title, section, model name, and prompt version match. Each record includes paper/paragraph IDs, the source text and hashes, generated propositions, model name, prompt version, and generation timestamp. Generated caches are ignored by Git. A cache from one model is not reused for another.

The client requests JSON output. Use an endpoint/model that supports OpenAI-compatible Chat Completions and JSON mode. For a hosted endpoint, pass its API base URL and model name and set `LLM_API_KEY` in the shell environment before running. The key is not written to the cache. Paragraph text is sent to the endpoint you explicitly configure, so check that service's data handling and costs before processing a full sample. API errors or invalid model output stop the run; completed paragraphs remain cached. A Hugging Face unauthenticated-request warning is from dataset loading and is separate from the local Ollama call.

The baseline retrieval runner continues to index original paragraphs. A separate comparison runner is available below for proposition indexing and paragraph-level evaluation. Query canonicalization, answer generation, and retrieval-loop behavior have not yet been implemented.

## Proposition Retrieval Smoke Test

The proposition cache must contain generated propositions for **every paragraph** in each evaluated paper. The retrieval runner fails with the missing paper/paragraph IDs if coverage is incomplete; it never silently treats missing propositions as non-relevant.

To try the pipeline before generating the full sample, choose one paper referenced by the sample with this command:

```bash
python - <<'PY'
import json
from pathlib import Path
from ragsys.qasper import load_split

sample_path = Path("data/samples/qasper_test_600_seed42.json")
sample = json.loads(sample_path.read_text(encoding="utf-8"))
data = load_split(sample["split"])
by_qid = data.by_qid()
paper_ids = sorted({by_qid[item["qid"]].paper_id for item in sample["questions"]})
for paper_id in sorted(paper_ids, key=lambda pid: (len(data.papers[pid].paragraphs), pid)):
    print(paper_id, len(data.papers[paper_id].paragraphs))
PY
```

Generate all paragraphs for one listed paper (replace `<paper-id>` with its ID):

```bash
python scripts/generate_propositions.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --paper-id <paper-id> \
  --base-url http://localhost:11434/v1 \
  --model qwen2.5-coder:7b
```

Then compare BM25 paragraph retrieval with BM25 proposition retrieval on that paper's questions:

```bash
python scripts/run_qasper_proposition_retrieval.py \
  --sample data/samples/qasper_test_600_seed42.json \
  --paper-id <paper-id> \
  --cache data/propositions/qasper_test_600_seed42.qwen2.5-coder-7b.jsonl \
  --model qwen2.5-coder:7b \
  --methods bm25 \
  --out-dir results/qasper_proposition_smoke
```

For the full comparison, omit `--paper-id` after generating complete cache coverage for all evaluated papers, and use `--methods bm25 dense hybrid`. The runner maps ranked propositions back to unique parent paragraphs before computing the same QASPER evidence metrics. It writes paired paragraph/proposition run files and summaries to `--out-dir`. Query canonicalization and answer generation are not part of this experiment yet.

## File Structure

| File | Description |
|---|---|
| `ragsys/qasper.py` | Loads QASPER from Hugging Face and formats it into papers, paragraph chunks, and questions; maps gold evidence strings to paragraph IDs |
| `ragsys/text.py` | Shared tokenizer for sparse retrieval |
| `ragsys/propositions.py` | OpenAI-compatible chat client and resumable paragraph-proposition cache |
| `ragsys/proposition_retrieval.py` | Proposition corpus and paragraph-level ranking deduplication |
| `ragsys/retrievers.py` | BM25, dense retriever (MiniLM + FAISS), and RRF hybrid |
| `ragsys/metrics.py` | Recall@k, Hit@k, Precision@k, MRR, and nDCG@k, maxed over annotators, with 95% confidence intervals |
| `scripts/make_sample.py` | Makes the fixed stratified evaluation sample |
| `scripts/generate_propositions.py` | Generates and caches propositions for papers in a QASPER sample |
| `scripts/run_qasper_retrieval.py` | Runs baseline retrieval methods on the sample and writes run files and summaries |
| `scripts/run_qasper_proposition_retrieval.py` | Compares original-paragraph and proposition retrieval on matching QASPER questions |
