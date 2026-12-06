import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ragsys.metrics import hit_at_k, ndcg_at_k, precision_at_k, question_metrics, recall_at_k, reciprocal_rank
from ragsys.proposition_retrieval import PropositionCorpus, search_paragraphs
from ragsys.propositions import (
    OpenAICompatibleGenerator,
    generate_for_papers,
    load_proposition_cache,
    load_propositions_for_papers,
)
from ragsys.qasper import Paper, Paragraph, Question
from ragsys.query_canonicalization import (
    canonicalize_questions,
    load_canonical_questions,
)
from ragsys.retrievers import BM25, HybridRRF
from ragsys.text import tokenize

DOCS = [
    "The model is trained on the AntiScam dataset of 220 dialogs.",
    "We evaluate perplexity and BLEU on held-out dialogs.",
    "Annotators labelled intents; inter-annotator kappa was 0.874.",
    "Dialogs dialogs dialogs about scams and persuasion.",
]


def brute_force_bm25(docs, query, k1=1.2, b=0.75):
    toks = [tokenize(d) for d in docs]
    n, avgdl = len(docs), sum(map(len, toks)) / len(docs)
    out = []
    for t in toks:
        tf, s = Counter(t), 0.0
        for term in tokenize(query):
            df = sum(term in d for d in toks)
            if df == 0:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            s += idf * tf[term] * (k1 + 1) / (tf[term] + k1 * (1 - b + b * len(t) / avgdl))
        out.append(s)
    return np.array(out)


def test_tokenize_stems_and_drops_stopwords():
    assert tokenize("The Dialogs were TRAINED, and evaluated!") == ["dialog", "were", "train", "evalu"]


def test_bm25_matches_formula():
    bm = BM25()
    bm.index(DOCS)
    for q in ["dialogs about scams", "annotator kappa", "BLEU perplexity dialogs", "unseen words only"]:
        assert np.allclose(bm.scores(q), brute_force_bm25(DOCS, q), atol=1e-5)


def test_bm25_ranking_and_ties():
    bm = BM25()
    bm.index(DOCS)
    assert bm.search("inter-annotator kappa", 1)[0][0] == 2
    # No matching terms: all scores tie at 0 and order falls back to doc index
    assert [i for i, _ in bm.search("zebra", 3)] == [0, 1, 2]


def test_metrics():
    ranked, gold = [5, 2, 9, 1], frozenset({2, 1, 7})
    assert recall_at_k(ranked, gold, 2) == 1 / 3
    assert recall_at_k(ranked, gold, 4) == 2 / 3
    assert hit_at_k(ranked, gold, 1) == 0.0 and hit_at_k(ranked, gold, 2) == 1.0
    assert precision_at_k(ranked, gold, 4) == 0.5
    assert reciprocal_rank(ranked, gold) == 0.5
    ideal = 1 + 1 / math.log2(3) + 1 / math.log2(4)
    assert math.isclose(ndcg_at_k(ranked, gold, 4), (1 / math.log2(3) + 1 / math.log2(5)) / ideal)


def test_question_metrics_max_over_annotators():
    m = question_metrics([3, 4, 5], [frozenset({9}), frozenset({4})], [1, 2])
    assert m["MRR"] == 0.5 and m["Hit@1"] == 0.0 and m["R@2"] == 1.0


class FixedRanking:
    def __init__(self, ranking):
        self.ranking, self.name = ranking, "fixed"

    def index(self, docs):
        pass

    def search(self, query, k):
        return [(d, 0.0) for d in self.ranking[:k]]


def test_rrf_fuses_ranks():
    rrf = HybridRRF([FixedRanking([0, 1, 2]), FixedRanking([2, 3, 0])], k_rrf=60, depth=3)
    ranked = rrf.search("q", 4)
    scores = dict(ranked)
    assert math.isclose(scores[0], 1 / 61 + 1 / 63)
    assert math.isclose(scores[2], 1 / 63 + 1 / 61)
    assert math.isclose(scores[1], 1 / 62)
    # 0 and 2 tie on fused score; lower doc index wins. 1 and 3 tie at 1/62 likewise.
    assert [d for d, _ in ranked] == [0, 2, 1, 3]


def test_rrf_depth_limits_contributions():
    rrf = HybridRRF([FixedRanking([0, 1, 2]), FixedRanking([2, 1, 0])], depth=1)
    assert [d for d, _ in rrf.search("q", 5)] == [0, 2]


class FixedPropositionGenerator:
    def __init__(self):
        self.calls = []

    def generate(self, title, section, paragraph):
        self.calls.append((title, section, paragraph))
        return [f"Claim from: {paragraph}"]


class FixedQuestionCanonicalizer:
    def __init__(self):
        self.calls = []

    def canonicalize_question(self, title, question):
        self.calls.append((title, question))
        return f"Canonical retrieval query: {question}"


def test_proposition_generation_caches_and_resumes(tmp_path):
    paper = Paper(
        "paper-1",
        "A title",
        "",
        [Paragraph(i, "Methods", f"Paragraph {i}") for i in range(3)],
    )
    output = tmp_path / "propositions.jsonl"
    generator = FixedPropositionGenerator()

    first = generate_for_papers([paper], generator, "test-model", output, max_new_paragraphs=1)
    assert first == {"paragraphs_total": 3, "cache_hits": 0, "generated": 1, "pending": 2}
    assert len(generator.calls) == 1

    second = generate_for_papers([paper], generator, "test-model", output, max_new_paragraphs=1)
    assert second == {"paragraphs_total": 3, "cache_hits": 1, "generated": 1, "pending": 1}
    assert len(generator.calls) == 2

    final = generate_for_papers([paper], generator, "test-model", output)
    assert final == {"paragraphs_total": 3, "cache_hits": 2, "generated": 1, "pending": 0}
    assert len(generator.calls) == 3

    records = load_proposition_cache(output)
    assert len(records) == 3
    assert {record["pid"] for record in records.values()} == {0, 1, 2}
    assert all(record["source_text"] == f"Paragraph {record['pid']}" for record in records.values())


def test_proposition_cache_invalidates_changed_source_and_model(tmp_path):
    paper = Paper("paper-1", "A title", "", [Paragraph(0, "Methods", "Original paragraph")])
    output = tmp_path / "propositions.jsonl"
    generator = FixedPropositionGenerator()

    generate_for_papers([paper], generator, "model-a", output)
    generate_for_papers([paper], generator, "model-b", output)
    paper.paragraphs[0].text = "Changed paragraph"
    generate_for_papers([paper], generator, "model-b", output)

    assert len(generator.calls) == 3
    records = load_proposition_cache(output)
    assert len(records) == 3
    assert {record["model"] for record in records.values()} == {"model-a", "model-b"}


def test_complete_proposition_cache_loads_for_paper(tmp_path):
    paper = Paper(
        "paper-1",
        "A title",
        "",
        [Paragraph(0, "Intro", "First paragraph"), Paragraph(1, "Methods", "Second paragraph")],
    )
    output = tmp_path / "propositions.jsonl"
    generate_for_papers([paper], FixedPropositionGenerator(), "test-model", output)

    propositions = load_propositions_for_papers(output, [paper], "test-model")

    assert propositions == {
        ("paper-1", 0): ["Claim from: First paragraph"],
        ("paper-1", 1): ["Claim from: Second paragraph"],
    }


def test_incomplete_proposition_cache_fails_with_missing_ids(tmp_path):
    paper = Paper(
        "paper-1",
        "A title",
        "",
        [Paragraph(0, "Intro", "First paragraph"), Paragraph(1, "Methods", "Second paragraph")],
    )
    output = tmp_path / "propositions.jsonl"
    generate_for_papers([paper], FixedPropositionGenerator(), "test-model", output, max_new_paragraphs=1)

    try:
        load_propositions_for_papers(output, [paper], "test-model")
    except ValueError as exc:
        assert "1 paragraphs missing" in str(exc)
        assert "paper-1:1" in str(exc)
    else:
        raise AssertionError("Expected incomplete proposition cache to fail")


def test_proposition_search_deduplicates_parent_paragraphs_in_rank_order():
    paper = Paper("paper-1", "A title", "", [Paragraph(0, "Intro", "Original paragraph")])
    corpus = PropositionCorpus(
        texts=["proposition 0a", "proposition 0b", "proposition 1"],
        paragraph_ids=[0, 0, 1],
    )
    ranking = FixedRanking([1, 0, 2])
    ranking.name = "fixed"

    result = search_paragraphs(ranking, corpus, "question", depth=2)

    assert result == [(0, 0.0), (1, 0.0)]


def test_query_canonicalization_cache_generates_once_and_reloads(tmp_path):
    paper = Paper("paper-1", "A title", "", [Paragraph(0, "Intro", "Paper text")])
    questions = [
        Question("q1", "paper-1", "What method was used?", []),
        Question("q2", "paper-1", "What data was used?", []),
    ]
    cache_path = tmp_path / "canonical-queries.jsonl"
    canonicalizer = FixedQuestionCanonicalizer()

    first = canonicalize_questions(
        questions, {"paper-1": paper}, canonicalizer, "test-model", cache_path
    )
    second = canonicalize_questions(
        questions, {"paper-1": paper}, canonicalizer, "test-model", cache_path
    )

    assert first == {"questions_total": 2, "cache_hits": 0, "generated": 2}
    assert second == {"questions_total": 2, "cache_hits": 2, "generated": 0}
    assert len(canonicalizer.calls) == 2
    assert load_canonical_questions(cache_path, questions, {"paper-1": paper}, "test-model") == {
        "q1": "Canonical retrieval query: What method was used?",
        "q2": "Canonical retrieval query: What data was used?",
    }


def test_query_canonicalization_cache_requires_complete_question_coverage(tmp_path):
    paper = Paper("paper-1", "A title", "", [Paragraph(0, "Intro", "Paper text")])
    questions = [
        Question("q1", "paper-1", "What method was used?", []),
        Question("q2", "paper-1", "What data was used?", []),
    ]
    cache_path = tmp_path / "canonical-queries.jsonl"
    canonicalize_questions(
        questions[:1], {"paper-1": paper}, FixedQuestionCanonicalizer(), "test-model", cache_path
    )

    try:
        load_canonical_questions(cache_path, questions, {"paper-1": paper}, "test-model")
    except ValueError as exc:
        assert "1 questions missing" in str(exc)
        assert "q2" in str(exc)
    else:
        raise AssertionError("Expected incomplete query cache to fail")


def test_query_canonicalization_invalidates_changed_question(tmp_path):
    paper = Paper("paper-1", "A title", "", [Paragraph(0, "Intro", "Paper text")])
    question = Question("q1", "paper-1", "Original question?", [])
    cache_path = tmp_path / "canonical-queries.jsonl"
    canonicalizer = FixedQuestionCanonicalizer()
    canonicalize_questions([question], {"paper-1": paper}, canonicalizer, "test-model", cache_path)

    question.question = "Changed question?"
    canonicalize_questions([question], {"paper-1": paper}, canonicalizer, "test-model", cache_path)

    assert len(canonicalizer.calls) == 2
    assert load_canonical_questions(cache_path, [question], {"paper-1": paper}, "test-model") == {
        "q1": "Canonical retrieval query: Changed question?"
    }


def test_openai_compatible_generator_uses_chat_api_and_parses_json(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(
                {"choices": [{"message": {"content": '{"propositions": ["A self-contained claim."]}'}}]}
            ).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = request.headers
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("ragsys.propositions.urlopen", fake_urlopen)
    generator = OpenAICompatibleGenerator(
        "http://localhost:11434/v1/", "local-model", api_key="test-key", timeout=15
    )

    result = generator.generate("Paper title", "Methods", "Original paragraph")

    assert result == ["A self-contained claim."]
    assert captured["url"] == "http://localhost:11434/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert captured["body"]["model"] == "local-model"
    assert captured["body"]["temperature"] == 0
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert captured["timeout"] == 15
    assert "Original paragraph" in captured["body"]["messages"][1]["content"]


def test_openai_compatible_generator_reports_empty_response(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(
                {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}]}
            ).encode("utf-8")

    monkeypatch.setattr("ragsys.propositions.urlopen", lambda request, timeout: Response())
    generator = OpenAICompatibleGenerator("http://localhost:11434/v1", "local-model")

    try:
        generator.generate("Paper title", "Methods", "Original paragraph")
    except ValueError as exc:
        assert "empty message content" in str(exc)
        assert "finish_reason=stop" in str(exc)
    else:
        raise AssertionError("Expected empty model output to raise a clear error")


def test_openai_compatible_canonicalizer_requests_canonical_query(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": '{"canonical_question": "Which method does the paper use?"}'
                            }
                        }
                    ]
                }
            ).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        captured["authorization"] = request.get_header("Authorization")
        return Response()

    monkeypatch.setattr("ragsys.propositions.urlopen", fake_urlopen)
    client = OpenAICompatibleGenerator("http://localhost:11434/v1", "local-model", api_key="test-key")

    canonical = client.canonicalize_question("A paper", "Which method does it use?")

    assert canonical == "Which method does the paper use?"
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert "Do not answer the question" in captured["body"]["messages"][0]["content"]
    assert "Which method does it use?" in captured["body"]["messages"][1]["content"]
    assert captured["authorization"] == "Bearer test-key"
