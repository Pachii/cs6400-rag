"""
Draw the fixed QASPER evaluation sample, stratified by answer type.

Allocation is proportional to each answer type's share of the split (largest
remainder rounding), so the sample keeps the split's mix of extractive,
abstractive, yes/no and unanswerable questions. The question ids are written
once and reused by every method, so all methods see exactly the same questions.

    python scripts/make_sample.py --split test --n 600 --seed 42
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ragsys.qasper import ANSWER_TYPES, load_split  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=["train", "dev", "test"])
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    data = load_split(args.split)
    strata: dict[str, list[str]] = {t: [] for t in ANSWER_TYPES}
    for q in data.questions:
        strata[q.answer_type].append(q.qid)
    total = len(data.questions)

    exact = {t: args.n * len(ids) / total for t, ids in strata.items()}
    alloc = {t: int(v) for t, v in exact.items()}
    for t in sorted(exact, key=lambda t: exact[t] - alloc[t], reverse=True)[: args.n - sum(alloc.values())]:
        alloc[t] += 1

    rng = random.Random(args.seed)
    sample = []
    for t in ANSWER_TYPES:
        ids = sorted(strata[t])
        for qid in rng.sample(ids, alloc[t]):
            sample.append({"qid": qid, "answer_type": t})

    by_qid = data.by_qid()
    n_retrieval = sum(by_qid[s["qid"]].has_text_evidence for s in sample)
    out = Path(args.out or ROOT / "data" / "samples" / f"qasper_{args.split}_{args.n}_seed{args.seed}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "split": args.split,
                "n": args.n,
                "seed": args.seed,
                "stratified_by": "majority answer type",
                "split_counts": {t: len(ids) for t, ids in strata.items()},
                "sample_counts": dict(Counter(s["answer_type"] for s in sample)),
                "n_with_text_evidence": n_retrieval,
                "questions": sample,
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(f"split counts:  {({t: len(ids) for t, ids in strata.items()})}")
    print(f"sample counts: {alloc}")
    print(f"questions with text evidence (used for retrieval metrics): {n_retrieval}/{args.n}")


if __name__ == "__main__":
    main()
