"""Generate and assess the four FiQA hybrid QA conditions on a fixed secondary-QA sample."""
from __future__ import annotations
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ("paragraph-original-hybrid", "proposition-original-hybrid", "paragraph-canonical-hybrid", "proposition-canonical-hybrid")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", default=ROOT / "data/samples/fiqa_qa_20_seed42.json")
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("workers must be positive")
    for name in VARIANTS:
        folder = ROOT / "results/fiqa_qa" / name
        commands = [
            [sys.executable, str(ROOT / "scripts/run_fiqa_answer_generation.py"), "--sample", str(args.sample),
             "--retrieval-run", str(ROOT / "results/fiqa_experiment/retrieval" / f"{name}.run.jsonl"),
             "--backend", "codex", "--model", args.model, "--workers", str(args.workers), "--top-k", "5", "--out-dir", str(folder)],
            [sys.executable, str(ROOT / "scripts/evaluate_fiqa_answers.py"), "--sample", str(args.sample),
             "--answers", str(folder / f"{name}.run.answers.jsonl"), "--model", args.model,
             "--workers", str(args.workers), "--out-dir", str(folder)],
        ]
        for command in commands:
            print(f"{name}: {Path(command[1]).stem}", flush=True)
            for attempt in range(3):
                completed = subprocess.run(command, cwd=ROOT)
                if completed.returncode == 0:
                    break
                if attempt == 2:
                    raise SystemExit(completed.returncode)
    print("Finished FiQA answer generation and assessment for all four conditions", flush=True)


if __name__ == "__main__":
    main()
