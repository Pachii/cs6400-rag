"""Build proposition-level search corpora and map rankings back to paragraphs."""
from __future__ import annotations

from dataclasses import dataclass

from .qasper import Paper
from .retrievers import Retriever


@dataclass
class PropositionCorpus:
    texts: list[str]
    paragraph_ids: list[int]

    @classmethod
    def from_paper(
        cls,
        paper: Paper,
        propositions: dict[tuple[str, int], list[str]],
    ) -> PropositionCorpus:
        texts: list[str] = []
        paragraph_ids: list[int] = []
        for paragraph in paper.paragraphs:
            key = (paper.paper_id, paragraph.pid)
            if key not in propositions:
                raise ValueError(f"missing propositions for paragraph {paper.paper_id}:{paragraph.pid}")
            for text in propositions[key]:
                texts.append(text)
                paragraph_ids.append(paragraph.pid)
        if not texts:
            raise ValueError(f"paper {paper.paper_id} has no propositions to index")
        return cls(texts, paragraph_ids)


def search_paragraphs(
    retriever: Retriever,
    corpus: PropositionCorpus,
    query: str,
    depth: int,
) -> list[tuple[int, float]]:
    """Search all propositions, then deduplicate by parent paragraph in rank order."""
    ranked_propositions = retriever.search(query, len(corpus.texts))
    ranked_paragraphs: list[tuple[int, float]] = []
    seen: set[int] = set()
    for proposition_id, score in ranked_propositions:
        paragraph_id = corpus.paragraph_ids[proposition_id]
        if paragraph_id not in seen:
            seen.add(paragraph_id)
            ranked_paragraphs.append((paragraph_id, score))
            if len(ranked_paragraphs) == depth:
                break
    return ranked_paragraphs
