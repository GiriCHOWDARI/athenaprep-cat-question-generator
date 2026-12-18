"""Validation pipeline: runs every check and turns the results into a verdict."""
from __future__ import annotations

from ..retrieval.kb import KnowledgeBase, default_kb
from ..schema import DIFFICULTIES, CheckResult, Question, ValidationReport
from .checks import (check_answer_key, check_concept_grounding, check_explanation, check_options_distinct,
                     check_schema, check_stem_clarity)
from .difficulty import DifficultyClassifier
from .duplicates import DuplicateDetector
from .explanation import rubric


class Validator:
    def __init__(self, kb: KnowledgeBase | None = None, judge_client=None, judge_samples: int = 3):
        self.kb = kb or default_kb()
        self.dups = DuplicateDetector(self.kb.reference)
        self.difficulty = DifficultyClassifier.default(self.kb.reference)
        self.judge_client = judge_client
        self.judge_samples = judge_samples

    def validate(self, q: Question, register: bool = True, judge_checks: list[CheckResult] | None = None) -> ValidationReport:
        """`judge_checks`: LLM-judge results computed by the caller (e.g. in parallel); skips the built-in judge call."""
        checks: list[CheckResult] = []
        checks += check_schema(q)
        if checks[0].passed:
            checks += check_answer_key(q)
            checks += check_options_distinct(q)
            checks += check_stem_clarity(q)
            checks += check_explanation(q)
            checks += check_concept_grounding(q, self.kb)
            if judge_checks is not None:
                checks += judge_checks
            elif self.judge_client is not None:
                from .llm_judge import llm_judge
                checks += llm_judge(q, self.judge_client, self.judge_samples)
        # duplicates
        hits = self.dups.check(q)
        if not hits:
            checks.append(CheckResult("duplicate", True, "info", ""))
        for h in hits:
            sev = "error" if h.kind in ("exact", "duplicate") else "warning"
            checks.append(CheckResult("duplicate", False, sev, f"{h.kind} of {h.other_id} (similarity {h.score:.2f})",
                                      {"other": h.other_id, "kind": h.kind, "score": round(h.score, 3)}))
        # difficulty
        pred = self.difficulty.predict(q)
        gap = abs(DIFFICULTIES.index(pred) - DIFFICULTIES.index(q.difficulty)) if q.difficulty in DIFFICULTIES else 2
        checks.append(CheckResult("difficulty_label", gap == 0, "info" if gap < 2 else "warning",
                                  "" if gap == 0 else f"labelled {q.difficulty}, classifier predicts {pred}",
                                  {"predicted": pred, "proba": [round(x, 3) for x in self.difficulty.predict_proba(q)]}))
        sev = {c.severity for c in checks if not c.passed}
        verdict = "reject" if "error" in sev else ("review" if "warning" in sev else "accept")
        report = ValidationReport(q.id, verdict, checks, predicted_difficulty=pred, scores=rubric(q, self.kb))
        if register and verdict != "reject":
            self.dups.add(q)
        return report
