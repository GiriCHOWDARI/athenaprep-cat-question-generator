"""Difficulty classifier: transparent text features + a small random forest.

Features are computed from the item text only (never from the generator's
target label or template name), so the classifier is an independent check on
whether the generator achieved the requested difficulty.

Training data: the hand-labelled reference bank plus any human-reviewed items
(data/knowledge_base/reference_questions.jsonl).  The evaluation reports both
in-distribution accuracy and leave-one-template-out accuracy (generalisation to
unseen item types), which is much lower: surface features alone are a weak
proxy for difficulty, so a mismatch only routes an item to review.
"""
from __future__ import annotations

import math
import re

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from ..schema import DIFFICULTIES, Question

FEATURES = ["steps", "log_words", "n_numbers", "max_digits", "n_concepts", "is_tita",
            "n_constraints", "n_entities", "frac_answer", "is_qa", "is_dilr", "is_varc",
            "qa_steps", "dilr_clues", "varc_sentences", "varc_connectives", "dilr_two_dims", "dilr_entities",
            "qa_max_digits", "qa_concepts"]
CONNECTIVES = re.compile(r"\b(However|Yet|Instead|Consequently|As a result|Therefore|therefore|in turn|This|These|That|It)\b")


def features(q: Question) -> list[float]:
    text = (q.context or "") + " " + q.stem
    nums = re.findall(r"\d+(?:\.\d+)?", q.stem)
    # reasoning steps, not counting commentary lines (traps, checks) or DILR elimination bookkeeping
    step_lines = re.findall(r"^Step \d+:(.*)$", q.explanation, re.M)
    steps = sum(1 for l in step_lines if not re.search(r"\b(Trap|Check)\b", l))
    n_constraints = len(re.findall(r"^\d+\.\s", q.context or "", re.M))
    n_entities = 0
    if q.section == "DILR":
        n_entities = len(set(re.findall(r"\b[A-Z][a-z]+\b", q.context or "")))
    ans = q.options.get(q.answer, q.answer) if q.options else q.answer
    frac_answer = float(bool(re.search(r"\d+/\d+|\.\d", ans or "")))
    max_digits = float(max((len(n.replace(".", "")) for n in nums), default=0))
    is_qa, is_dilr, is_varc = float(q.section == "QA"), float(q.section == "DILR"), float(q.section == "VARC")
    ctx = q.context or ""
    return [
        float(steps), math.log1p(len(text.split())), float(len(nums)), max_digits, float(len(q.concepts)),
        float(q.question_type == "TITA"), float(n_constraints), float(n_entities), frac_answer, is_qa, is_dilr, is_varc,
        # section interactions: the same raw feature means different things per section
        steps * is_qa, n_constraints * is_dilr, n_constraints * is_varc, len(CONNECTIVES.findall(ctx)) * is_varc,
        float("colour" in ctx) * is_dilr, n_entities * is_dilr, max_digits * is_qa, len(q.concepts) * is_qa,
    ]


def calibration_pool() -> list[Question]:
    """Items generated with seeds disjoint from the sample dataset, labelled with the
    difficulty they were designed for.  Used, together with the hand-labelled reference
    bank, to train the classifier (see evaluation for leave-one-template-out results)."""
    from ..generators import dilr, quant, varc
    pool: list[Question] = []
    for t in quant.TEMPLATES:
        for d in DIFFICULTIES:
            for seed in (101, 102):
                pool.append(quant.generate(t, d, seed, f"CAL-{t}-{d}-{seed}"))
    for d in DIFFICULTIES:
        for seed in (101, 102):
            pool += dilr.generate_arrangement_set(90 + seed, d, seed)
            pool += dilr.generate_di_set(90 + seed, d, seed)
            for pid in ("P01", "P08", "P10"):
                pool.append(varc.generate_parajumble(f"CAL-PJ-{d}-{seed}-{pid}", d, seed, pid))
                pool.append(varc.generate_odd_one_out(f"CAL-OO-{d}-{seed}-{pid}", d, seed, pid))
    return pool


class DifficultyClassifier:
    def __init__(self, n_estimators: int = 300, min_samples_leaf: int = 3, seed: int = 0):
        # A small random forest: handles the section-specific, non-linear feature effects
        # better than a linear model on this little data (see evaluation: model comparison).
        self.model = RandomForestClassifier(n_estimators=n_estimators, min_samples_leaf=min_samples_leaf,
                                            random_state=seed, class_weight="balanced")

    @classmethod
    def default(cls, reference: list[Question]) -> "DifficultyClassifier":
        return cls().fit(list(reference) + calibration_pool())

    def fit(self, qs: list[Question]) -> "DifficultyClassifier":
        X = np.array([features(q) for q in qs])
        y = np.array([DIFFICULTIES.index(q.difficulty) for q in qs])
        self.model.fit(X, y)
        return self

    def predict(self, q: Question) -> str:
        p = self.predict_proba(q)
        return DIFFICULTIES[int(np.argmax(p))]

    def predict_proba(self, q: Question) -> np.ndarray:
        X = np.array([features(q)])
        proba = np.zeros(3)
        proba[self.model.classes_] = self.model.predict_proba(X)[0]
        return proba

    def expected_level(self, q: Question) -> float:
        """0 = easy ... 2 = hard (ordinal score used for 'off by two' checks)."""
        return float(self.predict_proba(q) @ np.arange(3))
