"""Builds the sample dataset: a fixed, seeded generation plan across sections and difficulties."""
from __future__ import annotations

import json

from .generators import dilr, quant, varc
from .generators.llm_generator import question_from_llm_json
from .paths import DATA
from .schema import Question

# (template, difficulty, seed) - one item per template/difficulty pair, so that
# the batch contains no isomorphic clones of itself.
QA_PLAN = [
    ("time_work", "easy", 1), ("time_work", "hard", 2),
    ("profit_discount", "medium", 1), ("profit_discount", "hard", 3),
    ("interest", "hard", 2), ("trains", "medium", 4), ("trains", "hard", 1),
    ("speed_average", "easy", 2), ("replacement", "medium", 3),
    ("divisors", "hard", 1), ("remainder", "medium", 2), ("quadratic", "easy", 5),
    ("right_triangle", "hard", 2), ("arrangements", "medium", 1), ("committee", "hard", 1),
    ("dice", "easy", 3), ("ap_sum", "medium", 2), ("averages", "easy", 4),
]
DILR_PLAN = [("arr", "easy", 11), ("arr", "medium", 12), ("arr", "hard", 13),
             ("di", "easy", 21), ("di", "medium", 22), ("di", "hard", 23)]
VARC_PLAN = [("pj", "easy", 1, "P09"), ("pj", "medium", 2, "P02"), ("pj", "hard", 3, "P06"),
             ("oo", "easy", 4, "P07"), ("oo", "medium", 5, "P04"), ("oo", "hard", 6, "P05")]


def load_session_llm_samples() -> list[Question]:
    passages = json.loads((DATA / "llm_samples" / "rc_passages.json").read_text())
    rows = json.loads((DATA / "llm_samples" / "session_samples.json").read_text())
    out = []
    for r in rows:
        passage = passages.get(r.get("passage_id")) if r.get("passage_id") else None
        q = question_from_llm_json(r["response"], r["id"], r["section"], r["difficulty"],
                                   "claude-opus-5-5 (interactive session)", passage,
                                   {"retrieved_concepts": ["QA-TSD-01"] if "Speed" in r["response"]["topic"] else ["QA-RAT-01", "QA-PL-02"]})
        if r.get("passage_id"):
            q.metadata["set_id"] = r["passage_id"]
        q.metadata["provenance"] = ("Written by Claude Opus 5.5 in an interactive session following the RAG prompt "
                                    "in catqgen/generators/llm_generator.py; not produced by a batch API run.")
        out.append(q)
    return out


def build_dataset() -> list[Question]:
    qs: list[Question] = []
    for i, (t, d, s) in enumerate(QA_PLAN, 1):
        qs.append(quant.generate(t, d, s, f"QA-{i:02d}"))
    set_no = 1
    for kind, d, s in DILR_PLAN:
        qs += dilr.generate_arrangement_set(set_no, d, s) if kind == "arr" else dilr.generate_di_set(set_no, d, s)
        set_no += 1
    for j, (kind, d, s, pid) in enumerate(VARC_PLAN, 1):
        gen = varc.generate_parajumble if kind == "pj" else varc.generate_odd_one_out
        qs.append(gen(f"VARC-{j:02d}", d, s, pid))
    qs += load_session_llm_samples()
    return qs
