"""Fault injection: corrupt clean items in known ways and check that validation catches them.

Each fault returns a mutated deep copy and the name of the failure mode.  An
injected fault counts as *detected* if the validator's verdict is not
'accept' AND at least one failed check is one of the checks expected to fire
for that fault (so an unrelated warning does not count as a detection).
"""
from __future__ import annotations

import copy
import random
import re
from typing import Callable, Optional

from ..schema import OPTION_LABELS, Question

EXPECTED = {
    "wrong_key": {"answer_key", "explanation_matches_key", "llm_blind_solve"},
    "consistent_wrong_key": {"answer_key", "dilr_determined", "llm_blind_solve"},
    "duplicate_correct_option": {"unique_correct_option", "options_distinct"},
    "arithmetic_slip_in_explanation": {"explanation_arithmetic"},
    "explanation_contradicts_key": {"explanation_matches_key"},
    "dilr_clue_removed": {"dilr_unique_solution", "dilr_determined"},
    "dilr_contradictory_clue": {"dilr_solvable"},
    "verbatim_duplicate": {"duplicate"},
    "paraphrased_duplicate": {"duplicate"},
    "number_swapped_clone": {"duplicate"},
    "mislabelled_difficulty": {"difficulty_label"},
    "fabricated_rc_evidence": {"rc_evidence_verbatim"},
    "unverifiable_llm_item": {"answer_key"},
}


def _wrong_key(q: Question, rng) -> Optional[Question]:
    m = copy.deepcopy(q)
    m.id += "~wrong_key"
    if m.question_type == "MCQ":
        m.answer = rng.choice([l for l in OPTION_LABELS if l != q.answer])
    else:
        if q.answer.isdigit() and len(q.answer) > 1 and q.section == "VARC":
            d = list(q.answer); i = rng.randrange(len(d) - 1); d[i], d[i + 1] = d[i + 1], d[i]
            m.answer = "".join(d)
        else:
            try:
                m.answer = str(int(q.answer) + rng.choice([1, 2, -1]))
            except ValueError:
                return None
    return m


def _consistent_wrong_key(q: Question, rng) -> Optional[Question]:
    """Wrong key AND an explanation rewritten to agree with it - the realistic LLM failure,
    detectable only by independent verification."""
    m = _wrong_key(q, rng)
    if m is None:
        return None
    m.id = q.id + "~consistent_wrong_key"
    if m.question_type == "MCQ":
        new = f"Answer: {m.options[m.answer]} (option {m.answer})"
    else:
        new = f"Answer: {m.answer}"
    m.explanation = re.sub(r"Answer:.*$", new, m.explanation.strip(), flags=re.M)
    return m


def _dup_option(q: Question, rng) -> Optional[Question]:
    if q.question_type != "MCQ":
        return None
    m = copy.deepcopy(q)
    m.id += "~dup_option"
    other = rng.choice([l for l in OPTION_LABELS if l != q.answer])
    m.options[other] = q.options[q.answer]
    return m


COMPUTED = re.compile(r"\d[\d\.\s]*(?:[\+\-\*/x]\s*\(?\s*\d[\d\.\s]*\)?\s*)+=\s*(\d+)")


def _arith_slip(q: Question, rng) -> Optional[Question]:
    """Change the result of a computed equality ('12 + 18 = 30' -> '12 + 18 = 37').
    Definitional statements ('P = 1/6') are not arithmetic and are left alone."""
    lines = q.explanation.splitlines()
    cands = [(i, m) for i, l in enumerate(lines) if not l.startswith(("Answer", "Why not"))
             for m in COMPUTED.finditer(l)]
    if not cands:
        return None
    i, last = rng.choice(cands)
    new_val = str(int(last.group(1)) + rng.choice([1, 2, 3, 7]))
    lines[i] = lines[i][: last.start(1)] + new_val + lines[i][last.end(1):]
    m = copy.deepcopy(q)
    m.id += "~arith"
    m.explanation = "\n".join(lines)
    return m


def _contradict(q: Question, rng) -> Optional[Question]:
    if q.question_type != "MCQ":
        return None
    m = copy.deepcopy(q)
    m.id += "~contradict"
    other = rng.choice([l for l in OPTION_LABELS if l != q.answer])
    m.explanation = re.sub(r"Answer:.*$", f"Answer: {q.options[other]} (option {other})", m.explanation.strip(), flags=re.M)
    return m


def _drop_clue(q: Question, rng) -> Optional[Question]:
    v = q.verification
    if v.get("kind") != "dilr_arrangement":
        return None
    m = copy.deepcopy(q)
    m.id += "~drop_clue"
    clues = m.verification["clues"]
    del clues[rng.randrange(len(clues))]
    return m


def _contradictory_clue(q: Question, rng) -> Optional[Question]:
    if q.verification.get("kind") != "dilr_arrangement":
        return None
    m = copy.deepcopy(q)
    m.id += "~contra_clue"
    p = m.verification["people"][0]
    m.verification["clues"] += [{"t": "seat", "p": p, "i": 1}, {"t": "not_end", "p": p}]
    return m


def _mislabel(q: Question, rng) -> Optional[Question]:
    if q.difficulty == "medium":
        return None
    m = copy.deepcopy(q)
    m.id += "~mislabel"
    m.difficulty = "hard" if q.difficulty == "easy" else "easy"
    return m


def _fabricate_evidence(q: Question, rng) -> Optional[Question]:
    if not q.verification.get("evidence"):
        return None
    m = copy.deepcopy(q)
    m.id += "~fake_evidence"
    m.verification["evidence"] = ["The author argues that this approach has been proven to work in every country."]
    return m


def _strip_solution(q: Question, rng) -> Optional[Question]:
    if q.verification.get("kind") != "llm" or q.section != "QA":
        return None
    m = copy.deepcopy(q)
    m.id += "~no_code"
    m.verification.pop("solution_code", None)
    return m


ITEM_FAULTS: dict[str, Callable] = {
    "wrong_key": _wrong_key,
    "consistent_wrong_key": _consistent_wrong_key,
    "duplicate_correct_option": _dup_option,
    "arithmetic_slip_in_explanation": _arith_slip,
    "explanation_contradicts_key": _contradict,
    "dilr_clue_removed": _drop_clue,
    "dilr_contradictory_clue": _contradictory_clue,
    "mislabelled_difficulty": _mislabel,
    "fabricated_rc_evidence": _fabricate_evidence,
    "unverifiable_llm_item": _strip_solution,
}


def duplicate_faults(reference: list[Question], paraphrases: list[dict], rng) -> list[tuple[str, Question]]:
    from ..generators import quant
    out = []
    by_id = {q.id: q for q in reference}
    for r in reference[:10]:
        m = copy.deepcopy(r)
        m.id = r.id + "~verbatim"
        m.stem = "  " + r.stem.replace(" ", "  ") + " "
        out.append(("verbatim_duplicate", m))
    for p in paraphrases:
        m = copy.deepcopy(by_id[p["ref"]])
        m.id = p["ref"] + "~paraphrase"
        m.stem = p["stem"]
        out.append(("paraphrased_duplicate", m))
    for t in list(quant.TEMPLATES)[:10]:
        a = quant.generate(t, "medium", 201, f"CLONE-{t}-a")
        b = quant.generate(t, "medium", 202, f"CLONE-{t}-b")
        if a.stem != b.stem:
            out.append(("number_swapped_clone", (a, b)))  # type: ignore[arg-type]
    return out
