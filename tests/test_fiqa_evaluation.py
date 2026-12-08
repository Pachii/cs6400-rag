"""Regression checks for gold/reference separation, exact citations, and assessment caching."""
from argparse import Namespace
import json

import pytest

from ragsys.fiqa import Document, Fiqa, Question
from ragsys.fiqa_evaluation import validate_judgment
from scripts import evaluate_fiqa_answers as evaluation


def judgment(**overrides):
    return {"correctness": 2, "faithful": True, "answers_question": True,
            "supporting_evidence": [{"document_id": "retrieved", "quote": "retirement income"}],
            "rationale": "The answer matches the relevant reference and is supported by the retrieved text.", **overrides}


@pytest.mark.parametrize("evidence", [
    [{"document_id": "gold-only", "quote": "retirement income"}],
    [{"document_id": "retrieved", "quote": "retirement incomes"}],
    [{"document_id": "retrieved", "quote": ""}],
    [],
])
def test_no_fabricated_or_reference_only_citations(evidence):
    with pytest.raises(ValueError):
        validate_judgment(judgment(supporting_evidence=evidence),
                          [{"document_id": "retrieved", "text": "A pension provides retirement income."}],
                          "A pension provides retirement income.")


def test_abstention_can_be_faithful_but_incorrect():
    result = judgment(correctness=0, faithful=True, answers_question=False, supporting_evidence=[])
    assert validate_judgment(result, [], "Unanswerable")["correctness"] == 0


def test_evaluation_uses_gold_only_for_judging_and_invalidates_changed_answers(tmp_path, monkeypatch):
    data = Fiqa({"retrieved": Document("retrieved", "", "A pension provides retirement income."),
                 "gold-only": Document("gold-only", "", "Pensions are retirement income.")},
                [Question("q", "What is a pension?", frozenset({"gold-only"}))])
    monkeypatch.setattr(evaluation, "load_split", lambda *args: data)
    sample = tmp_path / "sample.json"
    sample.write_text(json.dumps({"split": "test", "questions": [{"qid": "q"}]}))
    answers = tmp_path / "answers.jsonl"
    row = {"qid": "q", "question": "What is a pension?", "answer": "Retirement income.",
           "sources": [{"document_id": "retrieved", "text": data.documents["retrieved"].text, "rank": 1}],
           "generation_seconds": 1.0}
    answers.write_text(json.dumps(row) + "\n")
    calls = []
    def generate(system, user, *args):
        request = json.loads(user)
        assert [r["document_id"] for r in request["reference_documents"]] == ["gold-only"]
        assert [r["document_id"] for r in request["retrieved_documents"]] == ["retrieved"]
        calls.append(request)
        return judgment(), {"cli_reported_tokens": 10}
    monkeypatch.setattr(evaluation, "generate_judgment", generate)
    args = Namespace(sample=sample, answers=answers, data_dir=tmp_path, out_dir=tmp_path / "out",
                     cache=tmp_path / "cache.jsonl", model="test", backend="codex", base_url=None,
                     workers=2, timeout=10)
    first = evaluation.evaluate(args)
    assert first["metrics"]["FullyCorrect"]["mean"] == 1.0
    assert first["n_assessable"] == 1
    assert evaluation.evaluate(args)["n_judged_this_run"] == 0
    row["answer"] = "A pension supplies retirement income."
    answers.write_text(json.dumps(row) + "\n")
    assert evaluation.evaluate(args)["n_judged_this_run"] == 1
    assert len(calls) == 2


def test_formatting_only_quote_alignment_preserves_exact_original_span():
    source = "A pension provides   retirement\nincome."
    result = validate_judgment(judgment(supporting_evidence=[{"document_id": "retrieved", "quote": "a pension provides retirement income"}]),
                              [{"document_id": "retrieved", "text": source}], "Retirement income.")
    assert result["supporting_evidence"][0]["quote"] == "A pension provides   retirement\nincome"
    assert result["supporting_evidence"][0]["quote"] in source


def test_assessable_abstention_receives_no_partial_credit():
    from ragsys.fiqa_evaluation import answer_metrics
    raw = judgment(correctness=1, faithful=True, answers_question=False, supporting_evidence=[])
    metrics = answer_metrics(raw, "Unanswerable")
    assert metrics["QrelAnswerScore"] == 0.0
    assert metrics["FullyCorrect"] == 0.0
    assert metrics["Faithful"] == 1.0
    assert raw["correctness"] == 1  # Preserve the raw judgment for audit.
    assert answer_metrics({**raw, "correctness": None}, "Unanswerable")["QrelAnswerScore"] is None
