"""Inspect downloaded BEIR FiQA data; no model calls or third-party packages.

Run: python tests/test_fiqa_dataset.py
The script validates the full dataset and writes length statistics only on success.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "fiqa"
REPORT = ROOT / "results" / "fiqa_inspection"
SOURCE = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/fiqa.zip"
EXPECTED_MD5 = "17918ed23cd04fb15047f73e6c3bd9d9"


def records(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def judgments(split: str) -> list[dict]:
    with (DATA / "qrels" / f"{split}.tsv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def length_stats(values: list[int]) -> dict:
    ordered = sorted(values)

    def percentile(p: float) -> float:
        # Linear interpolation at (n - 1) * p, matching common percentile tools.
        position = (len(ordered) - 1) * p
        lower, upper = math.floor(position), math.ceil(position)
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)

    return {
        "min": ordered[0],
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "p90": percentile(0.90),
        "p95": percentile(0.95),
        "p99": percentile(0.99),
        "max": ordered[-1],
    }


@unittest.skipUnless((DATA / "corpus.jsonl").exists(), "Download BEIR FiQA to data/fiqa first")
class TestFiqaDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = records(DATA / "corpus.jsonl")
        cls.queries = records(DATA / "queries.jsonl")
        cls.qrels = {split: judgments(split) for split in ("train", "dev", "test")}

    def test_archive_matches_published_checksum(self):
        self.assertEqual(hashlib.md5((DATA / "fiqa.zip").read_bytes()).hexdigest(), EXPECTED_MD5)

    def test_corpus_schema_and_unique_ids(self):
        self.assertEqual(len(self.corpus), 57_638)
        ids = []
        for document in self.corpus:
            self.assertIsInstance(document["_id"], str)
            self.assertTrue(document["_id"])
            self.assertIsInstance(document["title"], str)
            self.assertIsInstance(document["text"], str)
            ids.append(document["_id"])
        self.assertEqual(len(ids), len(set(ids)))

    def test_queries_have_unique_ids_and_nonempty_text(self):
        ids = []
        for query in self.queries:
            self.assertIsInstance(query["_id"], str)
            self.assertTrue(query["_id"])
            self.assertIsInstance(query["text"], str)
            self.assertTrue(query["text"].strip())
            ids.append(query["_id"])
        self.assertEqual(len(ids), len(set(ids)))

    def test_qrels_reference_existing_queries_and_documents(self):
        corpus_ids = {document["_id"] for document in self.corpus}
        query_ids = {query["_id"] for query in self.queries}
        for split, rows in self.qrels.items():
            pairs = set()
            for row in rows:
                with self.subTest(split=split, query=row["query-id"], document=row["corpus-id"]):
                    self.assertIn(row["query-id"], query_ids)
                    self.assertIn(row["corpus-id"], corpus_ids)
                    self.assertEqual(int(row["score"]), 1)
                    pair = (row["query-id"], row["corpus-id"])
                    self.assertNotIn(pair, pairs)
                    pairs.add(pair)

    def test_query_splits_are_disjoint_and_test_has_648_queries(self):
        sets = {split: {row["query-id"] for row in rows} for split, rows in self.qrels.items()}
        self.assertEqual(len(sets["test"]), 648)
        self.assertFalse(sets["train"] & sets["test"])
        self.assertFalse(sets["dev"] & sets["test"])
        self.assertFalse(sets["train"] & sets["dev"])
        self.assertEqual(set.union(*sets.values()), {query["_id"] for query in self.queries})


def write_report():
    corpus = records(DATA / "corpus.jsonl")
    words = [len(document["text"].split()) for document in corpus]
    characters = [len(document["text"]) for document in corpus]
    summary = {
        "source_url": SOURCE,
        "archive_md5": hashlib.md5((DATA / "fiqa.zip").read_bytes()).hexdigest(),
        "archive_sha256": hashlib.sha256((DATA / "fiqa.zip").read_bytes()).hexdigest(),
        "n_documents": len(corpus),
        "n_queries": len(records(DATA / "queries.jsonl")),
        "empty_texts": sum(not document["text"].strip() for document in corpus),
        "nonempty_titles": sum(bool(document["title"].strip()) for document in corpus),
        "measurement": "Original text field only; words = len(text.split()); characters = len(text).",
        "percentile_method": "Linear interpolation at (n - 1) * p",
        "word_counts": length_stats(words),
        "character_counts": length_stats(characters),
        "model_token_counts": None,
        "model_token_counts_note": "Not measured. Word counts are not MiniLM word-piece counts or truncation estimates.",
        "splits": {},
        "longest_by_words": [
            {"document_id": document["_id"], "words": len(document["text"].split()),
             "characters": len(document["text"]), "preview": document["text"][:300]}
            for document in sorted(corpus, key=lambda doc: len(doc["text"].split()), reverse=True)[:5]
        ],
    }
    for split in ("train", "dev", "test"):
        rows = judgments(split)
        summary["splits"][split] = {
            "n_queries": len({row["query-id"] for row in rows}), "n_judgments": len(rows),
            "relevance_values": sorted({int(row["score"]) for row in rows}),
        }
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    lines = ["# BEIR FiQA corpus inspection", "", f"Source: [official BEIR archive]({SOURCE}).",
             f"Archive MD5: `{summary['archive_md5']}`.", "",
             f"Documents: {len(corpus):,}. Queries: {summary['n_queries']:,}.",
             f"Empty texts: {summary['empty_texts']}. Nonempty titles: {summary['nonempty_titles']}.", "",
             "Lengths cover the original `text` field. Words are whitespace-separated units;",
             "characters are Python Unicode string lengths. These are not model tokens.", "",
             "| Unit | Mean | Median | Maximum | P90 | P95 | P99 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for unit, key in (("Words", "word_counts"), ("Characters", "character_counts")):
        stats = summary[key]
        lines.append(f"| {unit} | " + " | ".join(f"{stats[key]:,.2f}" for key in
                     ("mean", "median", "max", "p90", "p95", "p99")) + " |")
    lines += ["", "MiniLM word-piece counts and truncation rates have not been measured.", "",
              "| Split | Queries | Relevance judgments |", "|---|---:|---:|"]
    for split, counts in summary["splits"].items():
        lines.append(f"| {split} | {counts['n_queries']:,} | {counts['n_judgments']:,} |")
    lines += ["", "All validated relevance judgments have value 1. Tests cover archive checksum,",
              "schema, ID uniqueness, qrel references, and query split separation.", "",
              "Run `python tests/test_fiqa_dataset.py` to validate local data and regenerate these summaries.", ""]
    (REPORT / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {REPORT / 'summary.md'} and summary.json")


if __name__ == "__main__":
    if not (DATA / "corpus.jsonl").exists():
        sys.exit("Missing corpus: download and extract BEIR FiQA to data/fiqa first.")
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(TestFiqaDataset)
    )
    if not result.wasSuccessful():
        sys.exit(1)
    write_report()
