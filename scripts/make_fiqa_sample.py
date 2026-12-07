"""Save fixed FiQA question IDs, parallel to make_sample.py (no answer-type strata)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ragsys.fiqa import DATA_DIR, load_split  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--split", default="test", choices=["train", "dev", "test"])
    ap.add_argument("--n", type=int, default=None, help="default: all questions in the split")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=None)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = ap.parse_args()
    data = load_split(args.split, args.data_dir)
    n = len(data.questions) if args.n is None else args.n
    if not 1 <= n <= len(data.questions):
        ap.error(f"--n must be between 1 and {len(data.questions)}")
    ids = sorted(data.by_qid())
    selected = ids if n == len(ids) else random.Random(args.seed).sample(ids, n)
    by_qid = data.by_qid()
    output = Path(args.out) if args.out else ROOT / "data" / "samples" / f"fiqa_{args.split}_{n}_seed{args.seed}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    sample = {
        "split": args.split, "n": n, "seed": args.seed,
        "sampling": "full split" if n == len(ids) else "uniform random without replacement",
        "n_with_text_evidence": sum(by_qid[qid].has_text_evidence for qid in selected),
        "questions": [{"qid": qid} for qid in selected],
    }
    output.write_text(json.dumps(sample, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {output}: {n} questions; full {len(data.documents)}-document corpus retained")


if __name__ == "__main__":
    main()
