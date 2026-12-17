"""Automatic explanation-quality checks and rubric (E1-E5).

E1 answer_consistent  - the explanation's final 'Answer:' matches the key.
E2 stepwise           - at least two explicit reasoning steps.
E3 arithmetic_ok      - every pure-arithmetic equality 'expr = value' in the
                        text evaluates correctly (catches slips such as
                        '90 x 5/18 = 20').
E4 concept_grounded   - the explanation is close (retrieval score) to a KB
                        concept note for the item's topic, i.e. it applies a
                        known method rather than an invented one.
E5 pedagogy           - names a trap / eliminates distractors / gives a check.
"""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Optional

from ..generators.common import parse_number
from ..schema import Question

NUM = r"\d+(?:\.\d+)?"
ARITH_TOKEN = re.compile(r"^[\d\.\s\+\-\*/\(\)\^x×]+$")


def _safe_eval(expr: str) -> Optional[Fraction]:
    e = expr.strip().replace("×", "*").replace("^", "**")
    e = re.sub(r"(?<=[\d\)])\s*x\s*(?=[\d\(])", "*", e)
    if not re.fullmatch(r"[\d\.\s\+\-\*/\(\)]+", e) or not re.search(r"[\+\-\*/]", e):
        return None
    # exact arithmetic: wrap literals in Fraction
    e2 = re.sub(r"(\d+(?:\.\d+)?)", r"F('\1')", e)
    try:
        v = eval(e2, {"__builtins__": {}}, {"F": Fraction})
        return Fraction(v)
    except Exception:
        return None


def arithmetic_errors(text: str) -> list[str]:
    errs = []
    for line in text.splitlines():
        parts = line.split("=")
        for lhs, rhs in zip(parts, parts[1:]):
            # trailing arithmetic chunk of lhs, leading number of rhs
            m_l = re.search(r"([\d\.\s\+\-\*/\(\)\^x×]+)$", lhs)
            m_r = re.match(r"\s*(-?\d+(?:\.\d+)?(?:\s*/\s*\d+)?)", rhs)
            if not m_l or not m_r:
                continue
            expr = m_l.group(1).strip()
            if not expr or not (expr[0].isdigit() or expr[0] == "("):
                continue  # part of an algebraic expression such as '3n - 1204 = 0'
            expr = expr.lstrip(")+*/ ")
            if expr.count("(") != expr.count(")"):
                continue
            v = _safe_eval(expr)
            if v is None:
                continue
            try:
                r = Fraction(m_r.group(1).replace(" ", ""))
            except (ValueError, ZeroDivisionError):
                continue
            # allow rounding to the number of decimals shown
            dec = len(m_r.group(1).split(".")[1]) if "." in m_r.group(1) else 0
            tol = Fraction(1, 2 * 10 ** dec) if dec else Fraction(0)
            if "/" in m_r.group(1) and "/" not in expr and dec == 0:
                tol = Fraction(0)
            # integers shown after a non-integer result are treated as rounded
            if dec == 0 and v.denominator != 1 and r.denominator == 1:
                tol = Fraction(1, 2)
            if abs(v - r) > tol:
                errs.append(f"'{expr} = {m_r.group(1)}' (actual {float(v):.4g})")
    return errs


def final_answer_text(expl: str) -> Optional[str]:
    m = re.search(r"Answer:\s*(.+)$", expl.strip(), re.M)
    return m.group(1).strip() if m else None


def answer_consistent(q: Question) -> tuple[bool, str]:
    fa = final_answer_text(q.explanation)
    if fa is None:
        return False, "no 'Answer:' line"
    if q.question_type == "MCQ":
        opt = q.options.get(q.answer, "")
        if f"option {q.answer}" in fa:
            return True, ""
        a, b = parse_number(fa), parse_number(opt)
        if a is not None and b is not None and a == b:
            return True, ""
        if opt and opt.lower().rstrip(".") in fa.lower():
            return True, ""
        if fa.strip().rstrip(".") == q.answer:
            return True, ""
        return False, f"explanation concludes '{fa}' but key is {q.answer} ('{opt}')"
    a, b = parse_number(fa), parse_number(q.answer)
    ok = (a == b) if (a is not None and b is not None) else fa.strip() == q.answer.strip()
    return ok, "" if ok else f"explanation concludes '{fa}' but key is '{q.answer}'"


PEDAGOGY = re.compile(r"\b(trap|check|because|eliminat|instead|not needed|distractor|wrong|contradict|ignores|does not|why not)\b", re.I)


def rubric(q: Question, kb=None) -> dict[str, float]:
    steps = len(re.findall(r"^Step \d+:", q.explanation, re.M))
    e1, _ = answer_consistent(q)
    e3 = not arithmetic_errors(q.explanation)
    e4 = 0.0
    if kb is not None:
        hits = kb.retrieve_concepts(q.explanation + " " + q.stem, k=3, section=q.section)
        e4 = 1.0 if any(h.doc_id in q.concepts for h in hits) else 0.0
    return {
        "E1_answer_consistent": float(e1),
        "E2_stepwise": float(steps >= 2),
        "E3_arithmetic_ok": float(e3),
        "E4_concept_grounded": e4,
        "E5_pedagogy": float(bool(PEDAGOGY.search(q.explanation))),
    }
