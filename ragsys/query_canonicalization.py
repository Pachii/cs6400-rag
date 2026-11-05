"""Canonicalize and persist QASPER questions using an LLM."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from .qasper import Paper, Question

QUERY_PROMPT_VERSION = "canonical-query-v1"
QUERY_CACHE_SCHEMA_VERSION = 1


class QuestionCanonicalizer(Protocol):
    def canonicalize_question(self, title: str, question: str) -> str: ...


def _input_hash(title: str, question: str) -> str:
    encoded = json.dumps([title, question], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _cache_key(record: dict) -> tuple[str, str, str, str]:
    try:
        qid = record["qid"]
        input_hash = record["input_sha256"]
        model = record["model"]
        prompt_version = record["prompt_version"]
        if not all(isinstance(value, str) and value for value in (qid, input_hash, model, prompt_version)):
            raise TypeError
    except (KeyError, TypeError) as exc:
        raise ValueError("canonical-query cache record has invalid identity fields") from exc
    return qid, input_hash, model, prompt_version


def load_query_cache(path: Path) -> dict[tuple[str, str, str, str], dict]:
    """Load and validate canonicalized-question JSONL records."""
    cache: dict[tuple[str, str, str, str], dict] = {}
    if not path.exists():
        return cache
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError("record must be a JSON object")
                if record.get("schema_version") != QUERY_CACHE_SCHEMA_VERSION:
                    raise ValueError("unsupported or missing cache schema version")
                title = record.get("paper_title")
                original = record.get("original_question")
                canonical = record.get("canonical_question")
                if not all(isinstance(value, str) and value.strip() for value in (title, original, canonical)):
                    raise ValueError("title, original question, and canonical question must be non-empty strings")
                if _input_hash(title, original) != record.get("input_sha256"):
                    raise ValueError("question input does not match its stored hash")
                cache[_cache_key(record)] = record
            except (json.JSONDecodeError, ValueError) as exc:
                raise ValueError(f"invalid canonical-query cache at {path}:{line_number}: {exc}") from exc
    return cache


def _append_record(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")
        file.flush()
        os.fsync(file.fileno())


def _compact_cache(path: Path, cache: dict[tuple[str, str, str, str], dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temp_path = Path(file.name)
        for key in sorted(cache):
            file.write(json.dumps(cache[key], ensure_ascii=False) + "\n")
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp_path, path)


def canonicalize_questions(
    questions: list[Question],
    papers: dict[str, Paper],
    canonicalizer: QuestionCanonicalizer,
    model: str,
    cache_path: Path,
) -> dict[str, int]:
    """Generate missing canonical queries, checkpoint each one, and compact the cache."""
    if not model.strip():
        raise ValueError("model must not be empty")
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = load_query_cache(cache_path)
    needed: list[tuple[Question, Paper, str, tuple[str, str, str, str]]] = []
    for question in questions:
        paper = papers[question.paper_id]
        input_hash = _input_hash(paper.title, question.question)
        key = (question.qid, input_hash, model, QUERY_PROMPT_VERSION)
        needed.append((question, paper, input_hash, key))

    generated = 0
    for question, paper, input_hash, key in needed:
        if key in cache:
            continue
        canonical = canonicalizer.canonicalize_question(paper.title, question.question)
        if not isinstance(canonical, str) or not canonical.strip():
            raise ValueError(f"canonicalizer returned an empty query for {question.qid}")
        record = {
            "schema_version": QUERY_CACHE_SCHEMA_VERSION,
            "prompt_version": QUERY_PROMPT_VERSION,
            "model": model,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "qid": question.qid,
            "paper_id": question.paper_id,
            "paper_title": paper.title,
            "original_question": question.question,
            "input_sha256": input_hash,
            "canonical_question": canonical.strip(),
        }
        _append_record(cache_path, record)
        cache[key] = record
        generated += 1

    _compact_cache(cache_path, cache)
    return {"questions_total": len(needed), "cache_hits": len(needed) - generated, "generated": generated}


def load_canonical_questions(
    path: Path,
    questions: list[Question],
    papers: dict[str, Paper],
    model: str,
) -> dict[str, str]:
    """Load canonical queries and fail if any question is missing or mismatched."""
    cache = load_query_cache(path)
    canonical_by_qid: dict[str, str] = {}
    missing: list[str] = []
    for question in questions:
        paper = papers[question.paper_id]
        key = (
            question.qid,
            _input_hash(paper.title, question.question),
            model,
            QUERY_PROMPT_VERSION,
        )
        record = cache.get(key)
        if record is None:
            missing.append(question.qid)
        else:
            canonical_by_qid[question.qid] = record["canonical_question"]
    if missing:
        preview = ", ".join(missing[:10])
        more = f" (and {len(missing) - 10} more)" if len(missing) > 10 else ""
        raise ValueError(
            f"canonical-query cache {path} is incomplete for model {model!r}: "
            f"{len(missing)} questions missing: {preview}{more}. "
            "Canonicalize every question in the evaluation sample first."
        )
    return canonical_by_qid
