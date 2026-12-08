"""FiQA answer provenance, cache reuse, and preflight validation without model calls."""
from argparse import Namespace
import json

import pytest

from ragsys.fiqa import Document, Fiqa, Question
from scripts import run_fiqa_answer_generation as answers


def setup_run(tmp_path, monkeypatch):
    data = Fiqa({"d": Document("d", "", "A pension is retirement income."),
                 "x": Document("x", "", "Mortgage interest.")},
                [Question("q", "What is a pension?", frozenset({"d"}))])
    monkeypatch.setattr(answers, "load_split", lambda *args: data)
    sample = tmp_path / "sample.json"
    sample.write_text(json.dumps({"split": "test", "questions": [{"qid": "q"}]}))
    ranking = tmp_path / "hybrid.run.jsonl"
    ranking.write_text(json.dumps({"qid": "q", "retrieval_query": "rewritten query",
                                   "ranked": [{"document_id": "d"}]}))
    args = Namespace(sample=sample, data_dir=tmp_path, retrieval_run=ranking, backend="codex",
                     model="test", base_url=None, top_k=1, timeout=10, max_questions=None,
                     cache=tmp_path / "cache.jsonl", out_dir=tmp_path / "out")
    return args, data


def test_grounded_sources_cache_and_changed_context(tmp_path, monkeypatch):
    args, data = setup_run(tmp_path, monkeypatch)
    calls = []
    def generate(model, question, contexts, timeout, source_kind, **kwargs):
        calls.append((question, contexts, source_kind))
        return "Retirement income."
    monkeypatch.setattr(answers, "_generate_codex", generate)
    first = answers.run(args)
    assert calls == [("What is a pension?", [{"pid": "d", "text": "A pension is retirement income."}], "financial document")]
    assert first["qa_metrics"] is None
    output = json.loads(open(first["run_file"]).read())
    assert output["sources"] == [{"document_id": "d", "text": "A pension is retirement income.", "rank": 1}]
    assert answers.run(args)["n_generated_this_run"] == 0
    data.documents["d"].text = "Changed source text"
    assert answers.run(args)["n_generated_this_run"] == 1
    assert len(calls) == 2


@pytest.mark.parametrize("records", [
    [{"qid": "q", "ranked": [{"document_id": "missing"}]}],
    [{"qid": "q", "ranked": [{"document_id": "d"}, {"document_id": "d"}]}],
    [{"qid": "q", "ranked": []}, {"qid": "q", "ranked": []}],
    [],
])
def test_invalid_rankings_fail_before_generation(tmp_path, monkeypatch, records):
    args, _ = setup_run(tmp_path, monkeypatch)
    args.retrieval_run.write_text("\n".join(json.dumps(r) for r in records))
    def unexpected(*args):
        pytest.fail("model called before validation")
    monkeypatch.setattr(answers, "_generate_codex", unexpected)
    with pytest.raises(ValueError):
        answers.run(args)


def test_parallel_failure_checkpoints_success_and_resumes(tmp_path, monkeypatch):
    args, data = setup_run(tmp_path, monkeypatch)
    data.questions.append(Question("q2", "What is mortgage interest?", frozenset({"x"})))
    args.sample.write_text(json.dumps({"split": "test", "questions": [{"qid": "q"}, {"qid": "q2"}]}))
    args.retrieval_run.write_text("\n".join(json.dumps(row) for row in [
        {"qid": "q", "ranked": [{"document_id": "d"}]},
        {"qid": "q2", "ranked": [{"document_id": "x"}]},
    ]))
    args.workers = 2
    def generate(model, question, *args, **kwargs):
        if question == "What is mortgage interest?":
            raise RuntimeError("temporary service failure")
        return "Retirement income."
    monkeypatch.setattr(answers, "_generate_codex", generate)
    with pytest.raises(RuntimeError, match="successful answers checkpointed"):
        answers.run(args)
    assert [json.loads(line)["qid"] for line in args.cache.read_text().splitlines()] == ["q"]
    calls = []
    def resume(model, question, *args, **kwargs):
        calls.append(question)
        return "Interest charged on a mortgage."
    monkeypatch.setattr(answers, "_generate_codex", resume)
    summary = answers.run(args)
    assert calls == ["What is mortgage interest?"]
    assert summary["n_generated_this_run"] == 1
    rows = [json.loads(line) for line in open(summary["run_file"])]
    assert [row["qid"] for row in rows] == ["q", "q2"]
    assert rows[0]["sources"][0]["document_id"] == "d"
    assert rows[1]["sources"][0]["document_id"] == "x"
