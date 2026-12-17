"""Individual validation checks.  Each returns one or more `CheckResult`s.

Severity policy (used by the pipeline to decide the verdict):
  error   -> reject   (wrong key, unsolvable/ambiguous puzzle, exact duplicate, broken schema)
  warning -> review   (cannot verify, possible ambiguity, near duplicate, difficulty off by 2)
  info    -> accept   (recorded for analytics only)
"""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Optional

from ..generators import dilr as dilr_gen
from ..generators import quant
from ..generators.common import fmt, parse_number
from ..generators.varc import BACKREF_RE, load_passages
from ..retrieval.index import HybridIndex
from ..schema import OPTION_LABELS, CheckResult, Question
from .coherence import rank_orders
from .explanation import answer_consistent, arithmetic_errors
from .sandbox import run_solution


# ------------------------------------------------------------------ schema
def check_schema(q: Question) -> list[CheckResult]:
    problems = []
    if q.section not in ("QA", "VARC", "DILR"):
        problems.append(f"unknown section {q.section}")
    if q.difficulty not in ("easy", "medium", "hard"):
        problems.append(f"unknown difficulty {q.difficulty}")
    if not q.stem.strip():
        problems.append("empty stem")
    if q.question_type == "MCQ":
        if sorted(q.options) != list(OPTION_LABELS):
            problems.append(f"MCQ must have options A-D, got {sorted(q.options)}")
        if q.answer not in q.options:
            problems.append(f"answer '{q.answer}' is not an option label")
    elif q.question_type == "TITA":
        if q.options:
            problems.append("TITA question should not have options")
        if not q.answer.strip():
            problems.append("TITA answer is empty")
    else:
        problems.append(f"unknown question_type {q.question_type}")
    if not q.explanation.strip():
        problems.append("missing explanation")
    return [CheckResult("schema", not problems, "error" if problems else "info", "; ".join(problems))]


# ------------------------------------------------------------------ answer key
def _numeric_options(q: Question) -> dict[str, Optional[Fraction]]:
    return {k: parse_number(v) for k, v in q.options.items()}


def _match_value(q: Question, value: Fraction, unit: str = "", prefix: str = "") -> list[CheckResult]:
    """Compare an independently computed value with the stored key and the options."""
    out = []
    if q.question_type == "TITA":
        key = parse_number(q.answer)
        ok = key is not None and key == value
        out.append(CheckResult("answer_key", ok, "error" if not ok else "info",
                               "" if ok else f"key '{q.answer}' but independent solution is {fmt(value)}",
                               {"verified_value": str(value)}))
        return out
    nums = _numeric_options(q)
    matching = [k for k, v in nums.items() if v is not None and v == value]
    if not matching and value != 0:
        # options may be rounded ('choose the nearest value'): every option within 1% counts as correct,
        # so two such options make the item ambiguous
        matching = [k for k, v in nums.items() if v is not None and abs(v - value) / abs(value) < Fraction(1, 100)]
    key_ok = matching == [q.answer]
    detail = ""
    if not matching:
        detail = f"no option equals the independent solution {fmt(value)}"
    elif q.answer not in matching:
        detail = f"key is {q.answer} ('{q.options.get(q.answer)}') but the solution {fmt(value)} is option {matching[0]}"
    out.append(CheckResult("answer_key", q.answer in matching, "error" if q.answer not in matching else "info", detail,
                           {"verified_value": str(value), "matching_options": matching}))
    if len(matching) > 1:
        out.append(CheckResult("unique_correct_option", False, "error",
                               f"options {matching} all equal the correct value {fmt(value)}"))
    return out


def check_answer_key(q: Question, llm_judge=None) -> list[CheckResult]:
    v = q.verification or {}
    kind = v.get("kind")
    if kind == "quant_template":
        try:
            value = quant.verify_value(v["template"], v["params"], q.difficulty)
        except Exception as e:  # verifier crash = cannot verify
            return [CheckResult("answer_key", False, "warning", f"verifier failed: {e}")]
        res = _match_value(q, value, v.get("unit", ""), v.get("prefix", ""))
        stored = Fraction(v["answer_value"]) if v.get("answer_value") else None
        if stored is not None and stored != value:
            res.append(CheckResult("generator_consistency", False, "error",
                                   f"generator shortcut gave {fmt(stored)} but independent solver gives {fmt(value)}"))
        return res
    if kind == "llm" and q.section == "QA":
        code = v.get("solution_code")
        if not code:
            return [CheckResult("answer_key", False, "warning", "no solution_code: answer cannot be verified automatically")]
        value, err = run_solution(code)
        if value is None:
            return [CheckResult("answer_key", False, "warning", f"solution_code failed: {err}")]
        return _match_value(q, value)
    if kind == "dilr_arrangement":
        sols = dilr_gen.solve(v["people"], v["clues"], v.get("colours"))
        if len(sols) == 0:
            return [CheckResult("dilr_solvable", False, "error", "the clues are contradictory: no arrangement satisfies them")]
        answers = {dilr_gen.answer_from_solution(v["question"], s, c) for s, c in sols}
        res = [CheckResult("dilr_unique_solution", len(sols) == 1, "info" if len(sols) == 1 else "warning",
                           "" if len(sols) == 1 else f"{len(sols)} arrangements satisfy the clues", {"n_solutions": len(sols)})]
        if len(answers) > 1:
            res.append(CheckResult("dilr_determined", False, "error",
                                   f"the question's answer differs across valid arrangements: {sorted(answers)}"))
            return res
        ans = answers.pop()
        key_text = q.options.get(q.answer)
        ok = key_text == ans
        res.append(CheckResult("answer_key", ok, "info" if ok else "error",
                               "" if ok else f"key {q.answer} ('{key_text}') but the solved answer is '{ans}'", {"verified_value": ans}))
        n_match = sum(1 for t in q.options.values() if t == ans)
        if n_match > 1:
            res.append(CheckResult("unique_correct_option", False, "error", f"'{ans}' appears in {n_match} options"))
        return res
    if kind == "dilr_table":
        tab, qs = v["table"], v["question"]
        val = dilr_gen.di_answer(qs["kind"], tab, qs)
        res = []
        if qs["kind"] == "max_growth":
            g = sorted((Fraction(t[2] - t[0], t[0]) for t in tab.values()), reverse=True)
            if g[0] - g[1] < Fraction(1, 200):
                res.append(CheckResult("di_tie", False, "warning", "top two growth rates are within 0.5 percentage points"))
            ok = q.options.get(q.answer) == val
            res.append(CheckResult("answer_key", ok, "info" if ok else "error", "" if ok else f"key '{q.options.get(q.answer)}' but data gives '{val}'"))
            return res
        if qs["kind"] == "count_growth":
            border = [p for p, t in tab.items() for a, b in ((t[0], t[1]), (t[1], t[2])) if abs(Fraction(b - a, a) - Fraction(1, 10)) < Fraction(1, 200)]
            if border:
                res.append(CheckResult("di_borderline", False, "warning", f"growth of {sorted(set(border))} is within 0.5pp of the 10% threshold"))
        return res + _match_value(q, Fraction(val))
    if kind == "parajumble":
        order = v["original_order"]
        key = "".join(str(order.index(i) + 1) for i in range(len(order)))
        src = next((p for p in load_passages() if p["id"] == v["passage_id"]), None)
        res = [CheckResult("answer_key", key == q.answer, "info" if key == q.answer else "error",
                           "" if key == q.answer else f"key '{q.answer}' but the source order gives '{key}'", {"verified_value": key})]
        shown = re.findall(r"^\d+\.\s(.*)$", q.context or "", re.M)
        if src and shown != v["displayed"]:
            res.append(CheckResult("context_integrity", False, "error", "displayed sentences differ from the verification record"))
        return res
    if kind == "odd_one_out":
        key = str(v["odd_index"] + 1)
        return [CheckResult("answer_key", key == q.answer, "info" if key == q.answer else "error",
                            "" if key == q.answer else f"key '{q.answer}' but the inserted sentence is {key}", {"verified_value": key})]
    if q.section == "VARC" and q.context and q.options:
        return check_rc_support(q)
    return [CheckResult("answer_key", False, "warning", "no verification payload: route to human review")]


# ------------------------------------------------------------------ reading comprehension
def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower())).strip()


def check_rc_support(q: Question) -> list[CheckResult]:
    """Reference-based verification for RC: evidence must be verbatim and must support the key best."""
    passage = q.context or ""
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", passage) if s.strip()]
    ev = (q.verification or {}).get("evidence") or []
    res = []
    missing = [e for e in ev if _norm(e) not in _norm(passage)]
    res.append(CheckResult("rc_evidence_verbatim", not missing and bool(ev), "error" if missing else ("warning" if not ev else "info"),
                           f"evidence not found in passage: {missing}" if missing else ("" if ev else "no evidence spans provided")))
    idx = HybridIndex().fit([str(i) for i in range(len(sents))], sents)
    support = {}
    for k, opt in q.options.items():
        if ev:
            support[k] = max(idx.similarity(opt, e) for e in ev)
        else:
            support[k] = max(h.score for h in idx.search(opt, k=1))
    best = max(support, key=support.get)
    ranked = sorted(support.values(), reverse=True)
    margin = support[q.answer] - max(v for k, v in support.items() if k != q.answer)
    if best != q.answer:
        res.append(CheckResult("answer_key", False, "warning",
                               f"option {best} is better supported by the evidence ({support[best]:.2f}) than the key {q.answer} ({support[q.answer]:.2f})",
                               {"support": support}))
    else:
        res.append(CheckResult("answer_key", True, "info", f"key is the best-supported option (margin {margin:.2f})", {"support": support}))
    return res


# ------------------------------------------------------------------ ambiguity
ABSOLUTE = re.compile(r"\b(always|never|all|none|only|every|completely|entirely)\b", re.I)


def check_options_distinct(q: Question) -> list[CheckResult]:
    if q.question_type != "MCQ":
        return []
    norm = {k: _norm(v) for k, v in q.options.items()}
    dup_text = len(set(norm.values())) < len(norm)
    nums = _numeric_options(q)
    numeric = {k: v for k, v in nums.items() if v is not None}
    dup_num = len(numeric) == len(q.options) and len(set(numeric.values())) < len(numeric) and q.section != "VARC"
    res = [CheckResult("options_distinct", not (dup_text or dup_num), "error" if (dup_text or dup_num) else "info",
                       "two options are identical or numerically equal" if (dup_text or dup_num) else "")]
    banned = [k for k, v in q.options.items() if re.search(r"(all|none|both) of the (above|these)", v, re.I)]
    if banned:
        res.append(CheckResult("no_all_none_of_above", False, "warning", f"options {banned} use all/none of the above"))
    if q.section == "QA" and len(numeric) == 4:
        vals = sorted(numeric.values())
        tight = [(a, b) for a, b in zip(vals, vals[1:]) if b != 0 and abs(b - a) / abs(b) < Fraction(1, 100)]
        if tight:
            res.append(CheckResult("options_separated", False, "warning", "two numeric options are within 1% of each other"))
        key = numeric.get(q.answer)
        if key is not None and key.denominator == 1 and sum(1 for v in numeric.values() if v.denominator != 1) >= 2:
            res.append(CheckResult("distractor_plausibility", False, "warning", "integer key among fractional distractors gives the answer away"))
    if q.section == "VARC":
        lens = {k: len(v.split()) for k, v in q.options.items()}
        others = [l for k, l in lens.items() if k != q.answer]
        if lens[q.answer] > 1.5 * max(others):
            res.append(CheckResult("option_length_cue", False, "warning", "the key is much longer than every distractor"))
        m = ABSOLUTE.search(q.options[q.answer])
        if m and m.group(0).lower() not in _norm(q.context or "").split():
            res.append(CheckResult("absolute_language_in_key", False, "warning", "the key uses absolute language (always/never/only)"))
    return res


def check_stem_clarity(q: Question) -> list[CheckResult]:
    res = []
    s = q.stem
    if re.search(r"\b(approximately|about|roughly)\b", s, re.I) and not re.search(r"nearest|closest|round", s, re.I):
        res.append(CheckResult("rounding_specified", False, "warning", "approximate answer requested without a rounding rule"))
    if q.section == "QA" and q.question_type == "TITA":
        if parse_number(q.answer) is None:
            res.append(CheckResult("tita_numeric", False, "error", "TITA answer is not a number"))
    if q.section == "VARC" and q.topic == "Para-jumble":
        shown = re.findall(r"^\d+\.\s(.*)$", q.context or "", re.M)
        if shown and q.answer and q.answer[0].isdigit():
            opener = shown[int(q.answer[0]) - 1]
            if BACKREF_RE.match(opener):
                res.append(CheckResult("pj_opener", False, "error", f"the keyed opening sentence starts with a back-reference: '{opener[:40]}'"))
            ranked = rank_orders(shown)
            key_order = tuple(int(c) - 1 for c in q.answer)
            pos = [o for _, o in ranked].index(key_order) if key_order in [o for _, o in ranked] else -1
            res.append(CheckResult("pj_coherence_rank", True, "info", f"lexical coherence model ranks the key #{pos + 1} of {len(ranked)}",
                                   {"rank": pos + 1}))
    if q.section == "VARC" and q.topic == "Odd Sentence Out":
        shown = re.findall(r"^\d+\.\s(.*)$", q.context or "", re.M)
        if shown:
            from collections import Counter
            from ..generators.varc import passage_index
            attrib = [passage_index().search(s_, k=1)[0].doc_id for s_ in shown]
            theme = Counter(attrib).most_common(1)[0][0]
            odd = [str(i + 1) for i, a in enumerate(attrib) if a != theme]
            if not odd:
                res.append(CheckResult("oo_topic_attribution", True, "info",
                                       "all sentences attributed to one topic; the odd sentence is a same-topic near-miss (cannot confirm automatically)",
                                       {"attribution": attrib}))
            elif odd == [q.answer]:
                res.append(CheckResult("oo_topic_attribution", True, "info", "the key is the only sentence from a different topic",
                                       {"attribution": attrib}))
            else:
                res.append(CheckResult("oo_topic_attribution", False, "warning",
                                       f"sentences {odd} look off-topic but the key is {q.answer}; check that exactly one sentence is odd",
                                       {"attribution": attrib}))
    return res


# ------------------------------------------------------------------ explanation
def check_explanation(q: Question) -> list[CheckResult]:
    res = []
    ok, why = answer_consistent(q)
    res.append(CheckResult("explanation_matches_key", ok, "error" if not ok else "info", why))
    errs = arithmetic_errors(q.explanation)
    res.append(CheckResult("explanation_arithmetic", not errs, "warning" if errs else "info", "; ".join(errs)))
    if len(re.findall(r"^Step \d+:", q.explanation, re.M)) < 2 and q.section != "VARC":
        res.append(CheckResult("explanation_steps", False, "warning", "fewer than two explicit steps"))
    return res


# ------------------------------------------------------------------ grounding
def check_concept_grounding(q: Question, kb) -> list[CheckResult]:
    hits = kb.retrieve_concepts(q.stem + "\n" + q.explanation, k=3, section=q.section)
    ids = [h.doc_id for h in hits]
    if not q.concepts:
        return [CheckResult("concept_grounding", False, "warning", "no concept tags", {"retrieved": ids})]
    ok = any(c in ids for c in q.concepts)
    topic_ok = any(h.payload["topic"] == q.topic for h in hits)
    return [CheckResult("concept_grounding", ok or topic_ok, "info" if (ok or topic_ok) else "warning",
                        "" if (ok or topic_ok) else f"tagged {q.concepts} but retrieval finds {ids}; topic/method may be mislabelled",
                        {"retrieved": ids, "scores": [round(h.score, 3) for h in hits]})]
