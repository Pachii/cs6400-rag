"""Load BEIR FiQA into documents and questions, parallel to ragsys.qasper.

One original corpus entry is one retrieval unit; no further splitting. Unlike
QASPER, every question searches the entire corpus and has one document-level
relevance set. IDs remain strings; corpus order defines retriever positions.
The official archive is downloaded on first use if local files are absent.
"""
from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from urllib.request import urlretrieve
import zipfile

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "fiqa"
SOURCE_URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/fiqa.zip"
ARCHIVE_MD5 = "17918ed23cd04fb15047f73e6c3bd9d9"


@dataclass
class Document:
    document_id: str
    title: str
    text: str


@dataclass
class Question:
    qid: str
    question: str
    relevant_ids: frozenset[str]

    @property
    def has_text_evidence(self) -> bool:
        """FiQA analogue: at least one positive document judgment, not an answer span."""
        return bool(self.relevant_ids)


@dataclass
class Fiqa:
    documents: dict[str, Document]
    questions: list[Question]
    diagnostics: Counter = field(default_factory=Counter)

    @property
    def document_ids(self) -> list[str]:
        return list(self.documents)

    @property
    def texts(self) -> list[str]:
        return [document.text for document in self.documents.values()]

    def by_qid(self) -> dict[str, Question]:
        return {question.qid: question for question in self.questions}


def _ensure_files(data_dir: Path, split: str) -> None:
    if all((data_dir / name).is_file() for name in ("corpus.jsonl", "queries.jsonl", f"qrels/{split}.tsv")):
        return
    data_dir.mkdir(parents=True, exist_ok=True)
    archive = data_dir / "fiqa.zip"
    if not archive.exists():
        temporary = data_dir / "fiqa.zip.part"
        urlretrieve(SOURCE_URL, temporary)
        if hashlib.md5(temporary.read_bytes()).hexdigest() != ARCHIVE_MD5:
            raise ValueError("FiQA download checksum does not match the official BEIR release")
        temporary.replace(archive)
    if hashlib.md5(archive.read_bytes()).hexdigest() != ARCHIVE_MD5:
        raise ValueError("FiQA archive checksum does not match the official BEIR release")
    # Read only known members; never extract arbitrary archive paths.
    with zipfile.ZipFile(archive) as source:
        for name in ("corpus.jsonl", "queries.jsonl", "qrels/train.tsv", "qrels/dev.tsv", "qrels/test.tsv"):
            target = data_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read(f"fiqa/{name}"))


def _records(path: Path) -> dict[str, dict]:
    records: dict[str, dict] = {}
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            identifier = record.get("_id")
            if not isinstance(identifier, str) or not identifier or identifier in records:
                raise ValueError(f"invalid or duplicate ID at {path}:{line_number}")
            if not isinstance(record.get("text"), str) or not isinstance(record.get("title", ""), str):
                raise ValueError(f"invalid text/title at {path}:{line_number}")
            records[identifier] = record
    return records


def load_split(split: str, data_dir: Path | str = DATA_DIR) -> Fiqa:
    """split: train | dev | test. All splits share the complete corpus."""
    if split not in {"train", "dev", "test"}:
        raise ValueError(f"unknown FiQA split {split!r}")
    data_dir = Path(data_dir)
    _ensure_files(data_dir, split)
    corpus = _records(data_dir / "corpus.jsonl")
    queries = _records(data_dir / "queries.jsonl")
    if not corpus:
        raise ValueError("FiQA corpus is empty")
    documents = {
        did: Document(did, record.get("title", "").strip(), record["text"].strip())
        for did, record in corpus.items()
    }
    relevance: dict[str, set[str]] = {}
    pairs: set[tuple[str, str]] = set()
    with (data_dir / "qrels" / f"{split}.tsv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != ["query-id", "corpus-id", "score"]:
            raise ValueError("FiQA qrels must have query-id, corpus-id, score columns")
        for row in reader:
            qid, did = row["query-id"], row["corpus-id"]
            if qid not in queries or did not in documents:
                raise ValueError(f"qrel references unknown query/document: {qid}:{did}")
            if (qid, did) in pairs:
                raise ValueError(f"duplicate qrel: {qid}:{did}")
            pairs.add((qid, did))
            score = int(row["score"])
            if score not in {0, 1}:
                raise ValueError("FiQA binary evaluator requires qrel scores 0 or 1")
            relevance.setdefault(qid, set())
            if score > 0:
                relevance[qid].add(did)
    questions = [Question(qid, queries[qid]["text"].strip(), frozenset(ids)) for qid, ids in relevance.items()]
    if not questions or any(not q.question for q in questions):
        raise ValueError("FiQA split has no questions or contains empty questions")
    # Keep empty documents, including judged ones, so IDs and gold denominators survive.
    diagnostics = Counter(
        empty_documents=sum(not d.text for d in documents.values()),
        positive_qrels=sum(len(ids) for ids in relevance.values()),
        empty_relevant_documents=len({did for ids in relevance.values() for did in ids if not documents[did].text}),
        questions_without_positive_qrels=sum(not q.has_text_evidence for q in questions),
    )
    return Fiqa(documents, questions, diagnostics)
