"""Helpers shared by the template generators: number formatting, distractors, option shuffling."""
from __future__ import annotations

import random
from fractions import Fraction
from typing import Iterable, Optional

from ..schema import OPTION_LABELS


def fmt(x, unit: str = "", prefix: str = "") -> str:
    """Format a number the way a CAT paper would: integers plainly, terminating
    decimals with up to 2 places, everything else as a reduced fraction."""
    if isinstance(x, float):
        x = Fraction(x).limit_denominator(10_000)
    x = Fraction(x)
    if x.denominator == 1:
        s = str(x.numerator)
    else:
        d = x.denominator
        while d % 2 == 0:
            d //= 2
        while d % 5 == 0:
            d //= 5
        if d == 1 and (x * 100).denominator == 1:
            s = f"{float(x):.2f}".rstrip("0").rstrip(".")
        else:
            s = f"{x.numerator}/{x.denominator}"
    sep = "" if unit == "%" else " "
    return f"{prefix}{s}{(sep + unit) if unit else ''}"


def parse_number(s: str) -> Optional[Fraction]:
    """Inverse of `fmt` for option strings like 'Rs. 61', '60/7 hours', '12.5%'."""
    import re
    m = re.search(r"-?\d+(?:\.\d+)?(?:\s*/\s*\d+)?", s.replace(",", ""))
    if not m:
        return None
    tok = m.group(0).replace(" ", "")
    try:
        return Fraction(tok)
    except (ValueError, ZeroDivisionError):
        return None


def build_options(rng: random.Random, answer, distractors: Iterable, unit: str = "", prefix: str = "",
                  n: int = 4, max_value=None, decimals: int | None = None) -> tuple[dict[str, str], str, dict[str, str]]:
    """Return (options, correct_label, rationale_by_label).

    `distractors` is an iterable of (value, rationale) pairs produced by
    explicit error models (e.g. 'used arithmetic mean instead of harmonic').
    Values equal to the answer or to each other *after formatting* are dropped,
    then numeric perturbations top the list up if needed.
    """
    ans_s = fmt(answer, unit, prefix)
    chosen: list[tuple[str, str]] = []
    seen = {ans_s}
    for val, why in distractors:
        try:
            if Fraction(val) <= 0:
                continue
        except (TypeError, ValueError):
            continue
        if Fraction(answer).denominator == 1 and Fraction(val).denominator != 1:
            continue  # a fractional distractor next to an integer key gives the answer away
        s = fmt(val, unit, prefix)
        if s not in seen:
            seen.add(s)
            chosen.append((s, why))
        if len(chosen) == n - 1:
            break
    a = Fraction(answer)
    if max_value is not None:
        chosen = [(s_, w) for s_, w in chosen if (parse_number(s_) or 0) <= max_value]
    bumps = [Fraction(5, 4), Fraction(3, 4), Fraction(3, 2), Fraction(1, 2), Fraction(2), Fraction(6, 5)]
    for b in bumps:
        if len(chosen) == n - 1:
            break
        v = a * b
        if v.denominator != 1 and a.denominator == 1:
            v = Fraction(round(v))
        if decimals is not None:
            v = Fraction(round(float(v), decimals)).limit_denominator(10 ** decimals)
        if max_value is not None and v > max_value:
            continue
        s = fmt(v, unit, prefix)
        if s not in seen and v > 0:
            seen.add(s)
            chosen.append((s, "numeric perturbation of the answer"))
    step = 1
    while len(chosen) < n - 1 and a.denominator == 1:
        for v in (a + step, a - step):
            s = fmt(v, unit, prefix)
            if len(chosen) < n - 1 and v > 0 and s not in seen and (max_value is None or v <= max_value):
                seen.add(s)
                chosen.append((s, "adjacent integer"))
        step += 1
    items = [(ans_s, "correct")] + chosen
    rng.shuffle(items)
    options, rationale, correct = {}, {}, ""
    for lab, (s, why) in zip(OPTION_LABELS, items):
        options[lab] = s
        rationale[lab] = why
        if why == "correct":
            correct = lab
    return options, correct, rationale


def steps(*lines: str) -> str:
    return "\n".join(f"Step {i}: {l}" for i, l in enumerate(lines, 1))
