"""
Load QASPER v0.3 from Hugging Face into papers, paragraph chunks, and questions.

Source: the auto-converted Parquet copy of allenai/qasper (the repo itself is a
loading script that recent `datasets` versions won't run), pinned to one commit
so results stay reproducible. It is content-identical to AllenAI's S3 release.
The first call downloads it into the Hugging Face cache; later calls read the cache.

Parquet stores lists of records column-wise, e.g. a paper's questions are
{"question": [...], "question_id": [...], "answers": [...]}, so the loader zips
those columns back into one record at a time.

Chunking: one chunk per non-empty paragraph in `full_text`, in document order.
The abstract, section headers, figures and tables are not chunks.

Gold evidence: each annotator's evidence strings are mapped to paragraph ids by
exact match (after stripping whitespace). Evidence that cannot map to a text
paragraph is dropped and counted:
  - "float":   FLOAT SELECTED figure/table evidence
  - "header":  a section header chosen as evidence
  - "other":   anything else (mostly equations whose text differs from full_text)
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

ANSWER_TYPES = ("extractive", "abstractive", "boolean", "none")

HF_REPO = "allenai/qasper"
HF_REVISION = "06806e4608976fc2fac0a090ac425d5b2b29caf4"  # refs/convert/parquet as of 2026-11-02
HF_SPLITS = {"train": "train", "dev": "validation", "test": "test"}


@dataclass
class Paragraph:
    pid: int  # index within the paper
    section: str
    text: str


@dataclass
class Paper:
    paper_id: str
    title: str
    abstract: str
    paragraphs: list[Paragraph]

    @property
    def texts(self) -> list[str]:
        return [p.text for p in self.paragraphs]


@dataclass
class Annotation:
    answer_type: str
    answer: str
    evidence_ids: frozenset[int]
    num_dropped: int  # evidence strings that did not map to a text paragraph


@dataclass
class Question:
    qid: str
    paper_id: str
    question: str
    annotations: list[Annotation]

    @property
    def answer_type(self) -> str:
        """Majority answer type across annotators (ties go to the first annotator's)."""
        counts = Counter(a.answer_type for a in self.annotations)
        top = max(counts.values())
        return next(a.answer_type for a in self.annotations if counts[a.answer_type] == top)

    @property
    def gold_sets(self) -> list[frozenset[int]]:
        """Non-empty paragraph-level evidence sets, one per annotator that has text evidence."""
        return [a.evidence_ids for a in self.annotations if a.evidence_ids]

    @property
    def has_text_evidence(self) -> bool:
        return bool(self.gold_sets)


@dataclass
class Qasper:
    papers: dict[str, Paper]
    questions: list[Question]
    dropped: Counter = field(default_factory=Counter)

    def by_qid(self) -> dict[str, Question]:
        return {q.qid: q for q in self.questions}


def _answer(info: dict) -> tuple[str, str]:
    """Answer string and type, following the official qasper_evaluator.py."""
    if info["unanswerable"]:
        return "Unanswerable", "none"
    if info["extractive_spans"]:
        return ", ".join(info["extractive_spans"]), "extractive"
    if info["free_form_answer"]:
        return info["free_form_answer"], "abstractive"
    if info["yes_no"] is not None:
        return ("Yes" if info["yes_no"] else "No"), "boolean"
    raise ValueError(f"annotation {info.get('annotation_id')} has no answer")


def load_split(split: str) -> Qasper:
    """split: train | dev | test"""
    from datasets import load_dataset

    hf_split = HF_SPLITS[split]
    ds = load_dataset(
        HF_REPO, revision=HF_REVISION, data_files={hf_split: f"qasper/{hf_split}/0000.parquet"}, split=hf_split
    )

    papers: dict[str, Paper] = {}
    questions: list[Question] = []
    dropped: Counter = Counter()

    for p in ds:
        paper_id = p["id"]
        paragraphs: list[Paragraph] = []
        headers: set[str] = set()
        full_text = p["full_text"]
        for name, section_paragraphs in zip(full_text["section_name"], full_text["paragraphs"]):
            name = (name or "").strip()
            if name:
                headers.add(name)
                headers.add(name.split(":::")[-1].strip())
            for text in section_paragraphs or []:
                text = text.strip()
                if text:
                    paragraphs.append(Paragraph(len(paragraphs), name, text))
        papers[paper_id] = Paper(paper_id, p["title"], p["abstract"], paragraphs)

        text_to_ids: dict[str, list[int]] = {}
        for para in paragraphs:
            text_to_ids.setdefault(para.text, []).append(para.pid)

        qas = p["qas"]
        for question, qid, answers in zip(qas["question"], qas["question_id"], qas["answers"]):
            annotations = []
            # answers is column-wise too: {"answer": [...], "annotation_id": [...], "worker_id": [...]}
            for info in answers["answer"]:
                answer, answer_type = _answer(info)
                ids: set[int] = set()
                n_drop = 0
                for ev in info["evidence"]:
                    ev = ev.strip()
                    if ev in text_to_ids:
                        ids.update(text_to_ids[ev])
                        continue
                    n_drop += 1
                    if "FLOAT SELECTED" in ev:
                        dropped["float"] += 1
                    elif ev in headers:
                        dropped["header"] += 1
                    else:
                        dropped["other"] += 1
                annotations.append(Annotation(answer_type, answer, frozenset(ids), n_drop))
            questions.append(Question(qid, paper_id, question.strip(), annotations))

    return Qasper(papers, questions, dropped)
