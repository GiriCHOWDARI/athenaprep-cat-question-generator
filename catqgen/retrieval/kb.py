"""Knowledge base: verified concept notes + a verified reference question bank."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ..paths import CONCEPTS, REFERENCE_QUESTIONS
from ..schema import Question
from .index import Hit, HybridIndex


def _read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class KnowledgeBase:
    """Two indices over the same retrieval stack.

    * concept index - formulas / techniques, used to ground generation prompts
      and to check that an explanation applies the right method.
    * question index - verified reference questions, used as few-shot exemplars
      and as the corpus for duplicate detection.
    """

    def __init__(self, concepts_path: Path = CONCEPTS, questions_path: Path = REFERENCE_QUESTIONS):
        self.concepts = _read_jsonl(concepts_path)
        self.concept_by_id = {c["id"]: c for c in self.concepts}
        self.reference = [Question.from_dict(d) for d in _read_jsonl(questions_path)]
        self.concept_index = HybridIndex().fit(
            [c["id"] for c in self.concepts],
            [self.concept_text(c) for c in self.concepts],
            self.concepts,
        )
        self.question_index = HybridIndex(word_weight=0.5, char_weight=0.5).fit(
            [q.id for q in self.reference],
            [q.full_text() for q in self.reference],
            [q.to_dict() for q in self.reference],
        )

    @staticmethod
    def concept_text(c: dict) -> str:
        return f"{c['topic']}. {c['title']}. {c['text']}"

    def retrieve_concepts(self, text: str, k: int = 3, section: str | None = None) -> list[Hit]:
        flt = (lambda h: h.payload["section"] == section) if section else None
        return self.concept_index.search(text, k=k, filter_fn=flt)

    def retrieve_examples(self, text: str, k: int = 2, section: str | None = None, topic: str | None = None) -> list[Hit]:
        def flt(h: Hit) -> bool:
            if section and h.payload["section"] != section:
                return False
            if topic and h.payload["topic"] != topic:
                return False
            return True
        return self.question_index.search(text, k=k, filter_fn=flt)


@lru_cache(maxsize=1)
def default_kb() -> KnowledgeBase:
    return KnowledgeBase()
