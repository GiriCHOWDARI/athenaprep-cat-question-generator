"""DILR generator: constraint puzzles built *backwards* from a hidden solution.

1. Draw a random hidden arrangement (and attribute assignment for hard sets).
2. Enumerate candidate clues that are true for it.
3. Add clues in random order until a brute-force solver finds exactly one
   arrangement, then drop any clue that is redundant.  This guarantees a
   unique solution and keeps the set tight.
4. Ask questions whose answers are fixed by the clues.

The structured clue list is stored in `verification`, so the validator can
re-solve the puzzle independently, detect ambiguity (more than one solution,
or a question whose answer differs across solutions) and re-check the key.
Data Interpretation items store the data table and recompute the answer.
"""
from __future__ import annotations

import itertools
import random
from fractions import Fraction as F
from typing import Any, Iterable

from ..schema import OPTION_LABELS, Question
from .common import build_options, fmt, steps

NAMES = ["Aman", "Bela", "Chirag", "Divya", "Esha", "Farhan", "Gita", "Harsh"]
COLOURS = ["Red", "Blue", "Green", "Yellow", "White", "Black"]


# ------------------------------------------------------------------ clue logic
def holds(c: dict, seat: dict[str, int], col: dict[str, str] | None, n: int) -> bool:
    t = c["t"]
    if t == "seat":
        return seat[c["p"]] == c["i"]
    if t == "end":
        return seat[c["p"]] in (1, n)
    if t == "not_end":
        return seat[c["p"]] not in (1, n)
    if t == "imm_left":
        return seat[c["p"]] == seat[c["q"]] - 1
    if t == "adjacent":
        return abs(seat[c["p"]] - seat[c["q"]]) == 1
    if t == "not_adjacent":
        return abs(seat[c["p"]] - seat[c["q"]]) != 1
    if t == "left_of":
        return seat[c["p"]] < seat[c["q"]]
    if t == "gap":
        return abs(seat[c["p"]] - seat[c["q"]]) - 1 == c["g"]
    assert col is not None
    who = {v: k for k, v in col.items()}
    if t == "attr":
        return col[c["p"]] == c["c"]
    if t == "not_attr":
        return col[c["p"]] != c["c"]
    if t == "attr_seat":
        return seat[who[c["c"]]] == c["i"]
    if t == "attr_imm_right":
        return seat[who[c["c"]]] == seat[c["p"]] + 1
    if t == "attr_end":
        return seat[who[c["c"]]] in (1, n)
    if t == "attr_adjacent":
        return abs(seat[who[c["c1"]]] - seat[who[c["c2"]]]) == 1
    raise ValueError(t)


def render(c: dict) -> str:
    t = c["t"]
    return {
        "seat": lambda: f"{c['p']} sits in seat {c['i']}.",
        "end": lambda: f"{c['p']} sits at one of the two ends of the row.",
        "not_end": lambda: f"{c['p']} does not sit at either end of the row.",
        "imm_left": lambda: f"{c['p']} sits immediately to the left of {c['q']}.",
        "adjacent": lambda: f"{c['p']} and {c['q']} sit next to each other.",
        "not_adjacent": lambda: f"{c['p']} and {c['q']} do not sit next to each other.",
        "left_of": lambda: f"{c['p']} sits somewhere to the left of {c['q']}.",
        "gap": lambda: (f"Exactly {c['g']} {'person sits' if c['g']==1 else 'people sit'} between {c['p']} and {c['q']}."
                        if c["g"] else f"{c['p']} and {c['q']} sit next to each other."),
        "attr": lambda: f"{c['p']} likes {c['c']}.",
        "not_attr": lambda: f"{c['p']} does not like {c['c']}.",
        "attr_seat": lambda: f"The person in seat {c['i']} likes {c['c']}.",
        "attr_imm_right": lambda: f"The person who likes {c['c']} sits immediately to the right of {c['p']}.",
        "attr_end": lambda: f"The person who likes {c['c']} sits at one of the ends.",
        "attr_adjacent": lambda: f"The persons who like {c['c1']} and {c['c2']} sit next to each other.",
    }[t]()


def solve(people: list[str], clues: list[dict], colours: list[str] | None = None, limit: int | None = None):
    """Brute-force every arrangement; return all (seat, colour) solutions."""
    n = len(people)
    sols = []
    seat_clues = [c for c in clues if not c["t"].startswith(("attr", "not_attr"))]
    attr_clues = [c for c in clues if c["t"].startswith(("attr", "not_attr"))]
    for perm in itertools.permutations(people):
        seat = {p: i + 1 for i, p in enumerate(perm)}
        if not all(holds(c, seat, None, n) for c in seat_clues):
            continue
        if colours is None:
            sols.append((seat, None))
        else:
            for cp in itertools.permutations(colours):
                col = dict(zip(people, cp))
                if all(holds(c, seat, col, n) for c in attr_clues):
                    sols.append((seat, col))
                    if limit and len(sols) >= limit:
                        return sols
        if limit and len(sols) >= limit:
            return sols
    return sols


def candidate_clues(rng, seat, col, n, allow_seat: bool) -> list[dict]:
    people = list(seat)
    cl: list[dict] = []
    for p in people:
        if allow_seat:
            cl.append({"t": "seat", "p": p, "i": seat[p]})
        cl.append({"t": "end" if seat[p] in (1, n) else "not_end", "p": p})
    for p, q in itertools.permutations(people, 2):
        gap = abs(seat[p] - seat[q]) - 1
        if seat[p] == seat[q] - 1:
            cl.append({"t": "imm_left", "p": p, "q": q})
        if seat[p] < seat[q] and gap >= 1:
            cl.append({"t": "left_of", "p": p, "q": q})
        if p < q:
            if gap == 0:
                cl.append({"t": "adjacent", "p": p, "q": q})
            else:
                cl.append({"t": "not_adjacent", "p": p, "q": q})
                cl.append({"t": "gap", "p": p, "q": q, "g": gap})
    if col:
        who = {v: k for k, v in col.items()}
        for p in people:
            cl.append({"t": "attr", "p": p, "c": col[p]})
            for c in rng.sample([c for c in col.values() if c != col[p]], 2):
                cl.append({"t": "not_attr", "p": p, "c": c})
        for c, p in who.items():
            cl.append({"t": "attr_seat", "c": c, "i": seat[p]})
            if seat[p] in (1, n):
                cl.append({"t": "attr_end", "c": c})
            for q in people:
                if seat[p] == seat[q] + 1:
                    cl.append({"t": "attr_imm_right", "c": c, "p": q})
        for c1, c2 in itertools.combinations(list(who), 2):
            if abs(seat[who[c1]] - seat[who[c2]]) == 1:
                cl.append({"t": "attr_adjacent", "c1": c1, "c2": c2})
    rng.shuffle(cl)
    return cl


def build_puzzle(rng: random.Random, n: int, with_colours: bool, allow_seat: bool, max_direct_attr: int = 1):
    people = NAMES[:n]
    perm = people[:]
    rng.shuffle(perm)
    seat = {p: i + 1 for i, p in enumerate(perm)}
    colours = COLOURS[:n] if with_colours else None
    col = None
    if colours:
        cs = colours[:]
        rng.shuffle(cs)
        col = dict(zip(people, cs))
    cands = candidate_clues(rng, seat, col, n, allow_seat)
    # Prefer indirect clues; allow only a few that give an attribute away directly.
    direct = 0
    clues: list[dict] = []
    for c in cands:
        if c["t"] in ("attr", "attr_seat"):
            if direct >= max_direct_attr:
                continue
            direct += 1
        clues.append(c)
        if len(solve(people, clues, colours, limit=2)) == 1:
            break
    # prune redundant clues
    for c in list(clues):
        trial = [x for x in clues if x is not c]
        if len(solve(people, trial, colours, limit=2)) == 1:
            clues = trial
    assert len(solve(people, clues, colours)) == 1
    return people, seat, col, colours, clues


def elimination_trace(people, clues, colours) -> list[str]:
    """Explain the deduction as successive elimination of candidate arrangements."""
    remaining = solve(people, [], colours)
    total = len(remaining)
    used: list[dict] = []
    lines = [f"Without any clue there are {total} possible arrangements."]
    pool = list(clues)
    n = len(people)
    while pool:
        best = max(pool, key=lambda c: -sum(1 for s, col in remaining if holds(c, s, col, n)))
        remaining = [(s, col) for s, col in remaining if holds(best, s, col, n)]
        pool.remove(best)
        used.append(best)
        lines.append(f'Apply "{render(best)}" -> {len(remaining)} arrangement{"s remain" if len(remaining) != 1 else " remains"}.')
    return lines


def arrangement_str(seat, col) -> str:
    order = sorted(seat, key=seat.get)
    if col:
        return ", ".join(f"{seat[p]}: {p} ({col[p]})" for p in order)
    return ", ".join(f"{seat[p]}: {p}" for p in order)


def _questions(rng, people, seat, col, colours, clues, k=2):
    n = len(people)
    by_seat = {v: p for p, v in seat.items()}
    stated_seats = {c["p"] for c in clues if c["t"] == "seat"}
    stated_cols = {c["p"] for c in clues if c["t"] == "attr"}
    stated_seat_cols = {c["i"] for c in clues if c["t"] == "attr_seat"}
    qs = []
    pool = []
    for i in range(1, n + 1):
        if by_seat[i] not in stated_seats:
            pool.append(("who_seat", {"i": i}, f"Who sits in seat {i}?", by_seat[i], "people"))
    for p in people:
        if seat[p] < n:
            pool.append(("imm_right", {"p": p}, f"Who sits immediately to the right of {p}?", by_seat[seat[p] + 1], "people"))
    for p, q in itertools.combinations(people, 2):
        g = abs(seat[p] - seat[q]) - 1
        if not any(c["t"] in ("gap", "adjacent", "not_adjacent", "imm_left") and {c.get("p"), c.get("q")} == {p, q} for c in clues):
            pool.append(("between", {"p": p, "q": q}, f"How many people sit between {p} and {q}?", str(g), "numbers"))
    if col:
        for p in people:
            if p not in stated_cols:
                pool.append(("colour_of", {"p": p}, f"Which colour does {p} like?", col[p], "colours"))
        for p in [x for x in people if seat[x] not in stated_seat_cols]:
            pool.append(("colour_seat", {"i": seat[p]}, f"Which colour does the person in seat {seat[p]} like?", col[p], "colours"))
    rng.shuffle(pool)
    if col:  # hard sets should exercise both dimensions
        pool.sort(key=lambda it: 0 if it[0].startswith("colour") else 1)
    seen_kinds = set()
    for item in pool:
        if item[0] in seen_kinds or (col and len(qs) == 1 and item[0].startswith("colour") and qs[0][0].startswith("colour")):
            continue
        seen_kinds.add(item[0])
        qs.append(item)
        if len(qs) == k:
            break
    return qs


def _options(rng, correct: str, universe: list[str], exclude: Iterable[str] = ()):
    others = [u for u in universe if u != correct and u not in exclude]
    rng.shuffle(others)
    opts = [correct] + others[:3]
    rng.shuffle(opts)
    options = dict(zip(OPTION_LABELS, opts))
    return options, next(k for k, v in options.items() if v == correct)


def generate_arrangement_set(set_no: int, difficulty: str, seed: int, k: int = 2) -> list[Question]:
    rng = random.Random(f"dilr-arr:{difficulty}:{seed}")
    cfg = {"easy": (5, False, True), "medium": (6, False, False), "hard": (5, True, False)}[difficulty]
    n, with_col, allow_seat = cfg
    people, seat, col, colours, clues = build_puzzle(rng, n, with_col, allow_seat)
    intro = (f"{n} friends - {', '.join(people[:-1])} and {people[-1]} - sit in a row of {n} seats numbered 1 to {n} "
             f"from left to right, all facing north.")
    if col:
        intro += f" Each of them likes a different colour among {', '.join(colours[:-1])} and {colours[-1]}."  # type: ignore[index]
    context = intro + " The following is known:\n" + "\n".join(f"{i}. {render(c)}" for i, c in enumerate(clues, 1))
    trace = elimination_trace(people, clues, colours)
    out = []
    for j, (kind, args, stem, ans, universe) in enumerate(_questions(rng, people, seat, col, colours, clues, k)):
        uni = {"people": people, "colours": colours or [], "numbers": [str(x) for x in range(0, n - 1)]}[universe]
        options, label = _options(rng, ans, uni, exclude=[v for v in args.values() if isinstance(v, str)])
        expl = steps(*trace, f"The unique arrangement is {arrangement_str(seat, col)}.",
                     f"Therefore the answer to '{stem}' is {ans}.") + f"\nAnswer: {ans} (option {label})"
        topic = "Scheduling & Matching" if col else "Linear Arrangement"
        out.append(Question(
            id=f"DILR-{set_no:02d}{'abcd'[j]}", section="DILR", topic=topic,
            subtopic="arrangement with attributes" if col else "linear seating", difficulty=difficulty,
            question_type="MCQ", stem=stem, options=options, answer=label, explanation=expl,
            concepts=["DILR-ARR-01"] + (["DILR-SCH-01"] if col else []), context=context, generator="template:dilr",
            verification={"kind": "dilr_arrangement", "people": people, "colours": colours, "clues": clues,
                          "question": {"kind": kind, **args}},
            metadata={"set_id": f"DILR-SET-{set_no:02d}", "seed": seed, "n_clues": len(clues), "n_entities": n,
                      "dimensions": 2 if col else 1},
        ))
    return out


def answer_from_solution(qspec: dict, seat: dict, col: dict | None) -> str:
    by_seat = {v: p for p, v in seat.items()}
    k = qspec["kind"]
    if k == "who_seat":
        return by_seat[qspec["i"]]
    if k == "imm_right":
        return by_seat.get(seat[qspec["p"]] + 1, "nobody")
    if k == "between":
        return str(abs(seat[qspec["p"]] - seat[qspec["q"]]) - 1)
    if k == "colour_of":
        return col[qspec["p"]]  # type: ignore[index]
    if k == "colour_seat":
        return col[by_seat[qspec["i"]]]  # type: ignore[index]
    raise ValueError(k)


# ---------------------------------------------------------------- Data interpretation
PRODUCTS = ["Alpha", "Beta", "Gamma", "Delta"]
YEARS = [2022, 2023, 2024]


def _di_table(rng: random.Random) -> dict[str, list[int]]:
    while True:
        tab = {}
        for p in PRODUCTS:
            base = rng.choice(range(80, 260, 10))
            g1, g2 = rng.choice([-10, 0, 10, 15, 20, 25, 30, 40, 50]), rng.choice([-20, -10, 0, 10, 20, 25, 30, 40])
            y2 = base * (100 + g1) // 100
            y3 = y2 * (100 + g2) // 100
            tab[p] = [base, y2, y3]
        growth = sorted(((t[2] - t[0]) / t[0] for t in tab.values()), reverse=True)
        yoy = [(t[i + 1] - t[i]) / t[i] for t in tab.values() for i in (0, 1)]
        # keep 'highest growth' unambiguous and keep every growth rate clear of the 10% threshold
        if growth[0] - growth[1] > 0.05 and all(abs(g - 0.10) > 0.01 for g in yoy):
            return tab


def di_answer(kind: str, tab: dict[str, list[int]], args: dict) -> Any:
    if kind == "share":
        y = YEARS.index(args["year"])
        return F(tab[args["product"]][y] * 100, sum(t[y] for t in tab.values()))
    if kind == "max_growth":
        return max(tab, key=lambda p: F(tab[p][2] - tab[p][0], tab[p][0]))
    if kind == "count_growth":
        return F(sum(1 for t in tab.values() if t[1] > t[0] * F(110, 100) and t[2] > t[1] * F(110, 100)))
    raise ValueError(kind)


def generate_di_set(set_no: int, difficulty: str, seed: int) -> list[Question]:
    rng = random.Random(f"dilr-di:{difficulty}:{seed}")
    tab = _di_table(rng)
    header = "Product | " + " | ".join(map(str, YEARS))
    rows = "\n".join(f"{p} | " + " | ".join(str(v) for v in tab[p]) for p in PRODUCTS)
    context = ("The table below gives the annual revenue (in Rs. crore) of four products of a company.\n"
               f"{header}\n{rows}")
    qs = []
    if difficulty == "easy":
        prod, year = rng.choice(PRODUCTS), rng.choice(YEARS)
        ans = di_answer("share", tab, {"product": prod, "year": year})
        y = YEARS.index(year)
        tot = sum(t[y] for t in tab.values())
        stem = f"What percentage of the company's total revenue in {year} came from {prod}? (Choose the nearest value.)"
        ans_r = F(round(float(ans), 1)).limit_denominator(10)
        dis = [(F(round(float(F(tab[prod][y] * 100, tot - tab[prod][y])), 1)).limit_denominator(10), "divided by the other products' total"),
               (F(round(float(F(tab[prod][(y + 1) % 3] * 100, sum(t[(y + 1) % 3] for t in tab.values()))), 1)).limit_denominator(10), "read the wrong year"),
               (F(round(float(F(tab[prod][y] * 100, sum(tab[prod]))), 1)).limit_denominator(10), "divided by the product's three-year total")]
        for other in PRODUCTS:  # shares of the other products in the same year: plausible look-alikes
            if other != prod:
                dis.append((F(round(float(F(tab[other][y] * 100, tot)), 1)).limit_denominator(10), f"read {other}'s row"))
        dis = [(v, w) for v, w in dis if abs(v - ans_r) >= F(3, 2)]  # keep distractors >= 1.5pp away
        options, label, _ = build_options(rng, ans_r, dis, unit="%", decimals=1)
        expl = steps(f"Total revenue in {year} = " + " + ".join(str(t[y]) for t in tab.values()) + f" = {tot}.",
                     f"Share of {prod} = {tab[prod][y]} / {tot} x 100 = {float(ans):.2f}%, i.e. about {fmt(ans_r)}%.") + f"\nAnswer: {fmt(ans_r)}% (option {label})"
        qs.append(("share", {"product": prod, "year": year}, stem, options, label, expl, ["DILR-DI-01"]))
    elif difficulty == "medium":
        ans = di_answer("max_growth", tab, {})
        stem = f"Which product recorded the highest percentage growth in revenue from {YEARS[0]} to {YEARS[2]}?"
        lines = [f"{p}: ({tab[p][2]} - {tab[p][0]}) / {tab[p][0]} x 100 = {100*(tab[p][2]-tab[p][0])/tab[p][0]:.1f}%" for p in PRODUCTS]
        options = dict(zip(OPTION_LABELS, PRODUCTS))
        label = next(k for k, v in options.items() if v == ans)
        abs_best = max(PRODUCTS, key=lambda p: tab[p][2] - tab[p][0])
        expl = steps("Growth% = (2024 value - 2022 value) / 2022 value x 100.", *lines,
                     f"Highest: {ans}." + (f" Trap: {abs_best} has the largest absolute increase, but not the largest percentage increase." if abs_best != ans else "")) + f"\nAnswer: {ans} (option {label})"
        qs.append(("max_growth", {}, stem, options, label, expl, ["DILR-DI-01"]))
    else:
        ans = di_answer("count_growth", tab, {})
        stem = (f"For how many products did revenue grow by more than 10% in each of the two years "
                f"({YEARS[0]} to {YEARS[1]} and {YEARS[1]} to {YEARS[2]})?")
        lines = [f"{p}: {100*(tab[p][1]-tab[p][0])/tab[p][0]:.1f}% then {100*(tab[p][2]-tab[p][1])/tab[p][1]:.1f}%" for p in PRODUCTS]
        options = {lab: str(v) for lab, v in zip(OPTION_LABELS, [0, 1, 2, 3])}
        if int(ans) == 4:
            options = {lab: str(v) for lab, v in zip(OPTION_LABELS, [1, 2, 3, 4])}
        label = next(k for k, v in options.items() if v == str(int(ans)))
        expl = steps("Compute both year-on-year growth rates for every product:", *lines,
                     f"Products with both rates above 10%: {int(ans)}.") + f"\nAnswer: {int(ans)} (option {label})"
        qs.append(("count_growth", {}, stem, options, label, expl, ["DILR-DI-01"]))
    out = []
    for j, (kind, args, stem, options, label, expl, concepts) in enumerate(qs):
        out.append(Question(
            id=f"DILR-{set_no:02d}{'abcd'[j]}", section="DILR", topic="Data Interpretation", subtopic=kind,
            difficulty=difficulty, question_type="MCQ", stem=stem, options=options, answer=label, explanation=expl,
            concepts=concepts, context=context, generator="template:dilr",
            verification={"kind": "dilr_table", "table": tab, "years": YEARS, "question": {"kind": kind, **args}},
            metadata={"set_id": f"DILR-SET-{set_no:02d}", "seed": seed, "n_entities": len(PRODUCTS) * len(YEARS)},
        ))
    return out
