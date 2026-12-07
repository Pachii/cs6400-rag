"""FiQA-specific loader, scope, ID mapping, and runner regression tests."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ragsys.fiqa import load_split
from scripts.run_fiqa_retrieval import run_method


@pytest.fixture
def dataset(tmp_path):
    corpus = [
        {"_id": "900", "title": "", "text": "  pension retirement  "},
        {"_id": "12", "title": "", "text": "mortgage interest"},
        {"_id": "empty", "title": "", "text": "  "},
        {"_id": "unjudged", "title": "", "text": "retirement retirement"},
    ]
    queries = [{"_id": "q1", "text": "retirement"}, {"_id": "q2", "text": "mortgage"},
               {"_id": "other-split", "text": "tax"}]
    for name, rows in (("corpus", corpus), ("queries", queries)):
        (tmp_path / f"{name}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    (tmp_path / "qrels").mkdir()
    (tmp_path / "qrels" / "test.tsv").write_text(
        "query-id\tcorpus-id\tscore\nq1\t900\t1\nq1\tempty\t1\nq2\t12\t1\n"
    )
    return tmp_path


def test_loader_preserves_document_ids_empty_gold_and_split_scope(dataset):
    data = load_split("test", dataset)
    assert data.document_ids == ["900", "12", "empty", "unjudged"]
    assert data.texts == ["pension retirement", "mortgage interest", "", "retirement retirement"]
    assert set(data.by_qid()) == {"q1", "q2"}
    assert data.by_qid()["q1"].relevant_ids == frozenset({"900", "empty"})
    assert data.diagnostics["empty_relevant_documents"] == 1


@pytest.mark.parametrize("bad_row", ["missing\t900\t1", "q1\tmissing\t1", "q1\t900\t2"])
def test_loader_rejects_invalid_relevance(dataset, bad_row):
    (dataset / "qrels" / "test.tsv").write_text("query-id\tcorpus-id\tscore\n" + bad_row + "\n")
    with pytest.raises(ValueError):
        load_split("test", dataset)


def test_loader_rejects_duplicate_document_ids(dataset):
    with (dataset / "corpus.jsonl").open("a") as stream:
        stream.write(json.dumps({"_id": "900", "text": "duplicate"}) + "\n")
    with pytest.raises(ValueError, match="duplicate ID"):
        load_split("test", dataset)


def test_first_use_download_checks_and_extracts_known_members(tmp_path, monkeypatch):
    import hashlib
    import io
    import zipfile
    import ragsys.fiqa as fiqa

    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        archive.writestr("fiqa/corpus.jsonl", json.dumps({"_id": "d", "text": "finance"}) + "\n")
        archive.writestr("fiqa/queries.jsonl", json.dumps({"_id": "q", "text": "finance?"}) + "\n")
        for split in ("train", "dev", "test"):
            archive.writestr(f"fiqa/qrels/{split}.tsv", "query-id\tcorpus-id\tscore\nq\td\t1\n")
        archive.writestr("../../unexpected.txt", "must not be extracted")
    payload = content.getvalue()
    calls = []

    def download(url, target):
        calls.append(url)
        Path(target).write_bytes(payload)

    monkeypatch.setattr(fiqa, "urlretrieve", download)
    monkeypatch.setattr(fiqa, "ARCHIVE_MD5", hashlib.md5(payload).hexdigest())
    destination = tmp_path / "data"
    assert load_split("test", destination).by_qid()["q"].relevant_ids == frozenset({"d"})
    load_split("dev", destination)
    assert len(calls) == 1
    assert not (tmp_path / "unexpected.txt").exists()
    monkeypatch.setattr(fiqa, "ARCHIVE_MD5", "bad-checksum")
    with pytest.raises(ValueError, match="checksum"):
        load_split("test", tmp_path / "another")


def test_runner_indexes_once_and_allows_unjudged_candidates(dataset):
    data = load_split("test", dataset)

    class RecordingRetriever:
        calls = 0
        queries = []

        def index(self, docs):
            self.calls += 1
            assert docs == data.texts

        def search(self, query, k):
            self.queries.append(query)
            return [(3, 1.0), (0, 0.5)][:k]

    retriever = RecordingRetriever()
    ranked, _ = run_method(retriever, data.questions, data, 2, {"q1": "rewritten", "q2": "another"})
    assert retriever.calls == 1
    assert retriever.queries == ["rewritten", "another"]
    assert data.document_ids[ranked["q1"][0][0]] == "unjudged"


def test_sample_and_bm25_cli_write_document_level_metrics(dataset, tmp_path):
    sample = tmp_path / "sample.json"
    output = tmp_path / "results"
    subprocess.run([sys.executable, str(ROOT / "scripts/make_fiqa_sample.py"),
                    "--data-dir", str(dataset), "--out", str(sample)], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/run_fiqa_retrieval.py"),
                    "--data-dir", str(dataset), "--sample", str(sample),
                    "--methods", "bm25", "--out-dir", str(output)], check=True)
    summary = json.loads((output / "summary.json").read_text())
    rows = [json.loads(line) for line in (output / "bm25.run.jsonl").read_text().splitlines()]
    assert summary["n_documents"] == 4
    assert summary["n_evaluated"] == 2
    assert set(rows[0]["ranked"][0]) == {"document_id", "score"}
    assert {row["document_id"] for row in rows[0]["ranked"]} == {"900", "12", "empty", "unjudged"}
    # Empty judged documents remain in the gold denominator; one joint relevance
    # set is used, not a separate annotator-style set per relevant document.
    assert next(row for row in rows if row["qid"] == "q1")["metrics"]["R@1"] == 0.0
    assert next(row for row in rows if row["qid"] == "q1")["metrics"]["R@3"] == 0.5
    assert next(row for row in rows if row["qid"] == "q1")["metrics"]["R@5"] == 1.0
