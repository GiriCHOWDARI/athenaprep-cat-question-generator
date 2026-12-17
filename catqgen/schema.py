"""Structured output format shared by every generator, validator and evaluator.

Every generated item is a `Question`.  It serialises to plain JSON so the same
record can be stored, reviewed by humans, diffed, and fed back into evaluation.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Optional

Section = Literal["QA", "VARC", "DILR"]
Difficulty = Literal["easy", "medium", "hard"]
DIFFICULTIES: tuple[str, ...] = ("easy", "medium", "hard")
OPTION_LABELS = ("A", "B", "C", "D")


@dataclass
class Question:
    id: str
    section: str                     # QA | VARC | DILR
    topic: str                       # e.g. "Time & Work", "Para-jumble"
    subtopic: str
    difficulty: str                  # target difficulty requested from the generator
    question_type: str               # "MCQ" or "TITA" (type-in-the-answer, CAT style)
    stem: str
    options: dict[str, str]          # {"A": "...", ...}; empty for TITA
    answer: str                      # option label for MCQ, raw value for TITA
    explanation: str
    concepts: list[str] = field(default_factory=list)   # KB concept ids used
    context: Optional[str] = None    # passage / data set for VARC & DILR sets
    generator: str = "template"      # template | llm:<model>
    # Machine-checkable payload that lets the validator re-derive the answer
    # independently (template parameters, DILR constraints, original sentence order...).
    verification: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------ helpers
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Question":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in d.items() if k in known})

    def full_text(self) -> str:
        """Text used for retrieval / duplicate detection."""
        parts = [self.context or "", self.stem]
        parts += [f"{k}) {v}" for k, v in sorted(self.options.items())]
        return "\n".join(p for p in parts if p)

    def fingerprint(self) -> str:
        norm = " ".join(self.full_text().lower().split())
        return hashlib.sha1(norm.encode()).hexdigest()[:16]

    def correct_option_text(self) -> Optional[str]:
        if self.question_type == "MCQ":
            return self.options.get(self.answer)
        return self.answer


@dataclass
class CheckResult:
    name: str
    passed: bool
    severity: Literal["info", "warning", "error"] = "info"
    detail: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationReport:
    question_id: str
    verdict: Literal["accept", "review", "reject"]
    checks: list[CheckResult]
    predicted_difficulty: Optional[str] = None
    scores: dict[str, float] = field(default_factory=dict)

    def failed(self) -> list[CheckResult]:
        return [c for c in self.checks if not c.passed]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def dump_questions(questions: list[Question], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([q.to_dict() for q in questions], f, indent=2, ensure_ascii=False)


def load_questions(path: str) -> list[Question]:
    with open(path, encoding="utf-8") as f:
        return [Question.from_dict(d) for d in json.load(f)]
