"""VARC generator: para-jumbles and odd-sentence-out built from coherent source paragraphs.

The answer key is known *by construction* (the original sentence order, the
position of the inserted sentence), and stored in `verification` so the
validator can re-derive it.  The harder problem for verbal items is
*ambiguity*: a jumble can have two defensible orders, an "odd" sentence can
fit the paragraph.  `catqgen.validation.coherence` scores every possible order
and flags items whose key does not clearly win.

Difficulty control:
* para-jumble - 4 sentences (easy) vs 5 sentences (medium) vs 5 sentences with
  explicit connectives removed (hard), so the solver must rely on meaning.
* odd-one-out - the intruder comes from a passage far away in embedding space
  (easy) or from the nearest other passage (hard), found with the retrieval index.
"""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache

from ..paths import PASSAGES
from ..retrieval.index import HybridIndex
from ..schema import Question
from .common import steps

CONNECTIVE_RE = re.compile(r"^(However|Yet|Instead|Consequently|As a result|Therefore|Then|Later|Only later|"
                           r"In turn|Through it|This|These|That|Those|It|Each|Such|Because|Cheaper|The lesson|"
                           r"The motivation|The extra|The duration|Recruits|Firms|Statistics|Evidence|Copying|"
                           r"Movable|Psychologists|Scientists|Their)\b", re.I)
BACKREF_RE = re.compile(r"^(However|Yet|Instead|Consequently|As a result|Therefore|Then|In turn|Through it|This|These|"
                        r"That|Those|It|Each|Such|Only later|Later|The lesson|The extra)\b", re.I)


@lru_cache(maxsize=1)
def load_passages() -> list[dict]:
    with open(PASSAGES, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


@lru_cache(maxsize=1)
def passage_index() -> HybridIndex:
    ps = load_passages()
    return HybridIndex().fit([p["id"] for p in ps], [" ".join(p["sentences"]) for p in ps], ps)


def strip_connective(s: str) -> str:
    """Remove an explicit discourse marker so ordering must rely on meaning (hard items)."""
    m = re.match(r"^(However|Consequently|As a result|Yet|Instead|Therefore),\s*", s)
    if m:
        rest = s[m.end():]
        return rest[0].upper() + rest[1:]
    s = re.sub(r",\s*(however|in turn),", "", s)
    return s


MID_MARKERS = re.compile(r"\b(in turn|therefore|then|however|these|this|that|those|it|its|they|such)\b", re.I)
STOP = set("the a an of to and in is are be by for that this it as on with only not its their them they can "
           "more most than so which who when what from has have had been were was".split())


def _stem(w: str) -> str:
    w = w.lower().strip(".,:;'\"()")
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def link_reason(prev: str, cur: str) -> str:
    m = BACKREF_RE.match(cur)
    if m:
        return f"it opens with '{m.group(0)}', which refers back to the previous sentence"
    w1 = {_stem(w) for w in prev.split()} - STOP
    w2 = {_stem(w) for w in cur.split()} - STOP
    common = sorted(w1 & w2, key=len, reverse=True)[:2]
    mm = MID_MARKERS.search(" ".join(cur.split()[:8]))
    parts = []
    if mm:
        parts.append(f"the word '{mm.group(0)}' points back to what was just said")
    if common:
        parts.append("it picks up '" + "', '".join(common) + "' from it")
    return " and ".join(parts) if parts else "it states the next step in the argument"


def generate_parajumble(qid: str, difficulty: str, seed: int, passage_id: str | None = None) -> Question:
    rng = random.Random(f"pj:{difficulty}:{seed}")
    ps = load_passages()
    p = next(x for x in ps if x["id"] == passage_id) if passage_id else rng.choice(ps)
    k = 4 if difficulty == "easy" else 5
    sents = p["sentences"][:k]
    if difficulty == "hard":
        sents = [strip_connective(s) for s in sents]
    order = list(range(k))
    while order == sorted(order):
        rng.shuffle(order)
    # displayed sentence j (1-based) is original sentence order[j]
    displayed = [sents[i] for i in order]
    key = "".join(str(order.index(i) + 1) for i in range(k))
    context = "\n".join(f"{j+1}. {s}" for j, s in enumerate(displayed))
    lab = {i: order.index(i) + 1 for i in range(k)}
    lines = [f"Sentence {lab[0]} is the opener: it introduces the subject ({p['domain']}) without referring to anything earlier."]
    for a, b in zip(range(k - 1), range(1, k)):
        lines.append(f"Sentence {lab[b]} follows {lab[a]} because {link_reason(sents[a], sents[b])}.")
    lines.append(f"Sentence {lab[k-1]} closes the paragraph with its conclusion.")
    expl = steps(*lines) + f"\nAnswer: {key}"
    return Question(
        id=qid, section="VARC", topic="Para-jumble", subtopic=f"{k}-sentence jumble", difficulty=difficulty,
        question_type="TITA",
        stem=(f"The {k} sentences given below, labelled 1 to {k}, when properly sequenced form a coherent paragraph. "
              f"Decide on the proper order and key in the sequence of {k} numbers as your answer."),
        options={}, answer=key, explanation=expl, concepts=["VARC-PJ-01"], context=context, generator="template:varc",
        verification={"kind": "parajumble", "passage_id": p["id"], "displayed": displayed, "original_order": order},
        metadata={"seed": seed, "n_sentences": k, "connectives_removed": difficulty == "hard"},
    )


def generate_odd_one_out(qid: str, difficulty: str, seed: int, passage_id: str | None = None) -> Question:
    rng = random.Random(f"oo:{difficulty}:{seed}")
    ps = load_passages()
    p = next(x for x in ps if x["id"] == passage_id) if passage_id else rng.choice(ps)
    idx = passage_index()
    hits = idx.search(" ".join(p["sentences"]), k=len(ps))
    others = [h for h in hits if h.doc_id != p["id"]]
    if difficulty == "hard":
        # same topic, broken thread: a hand-written near-miss sentence
        donor, intruder = p, p["near_miss"]
    else:
        donor = others[0].payload if difficulty == "medium" else others[-1].payload
        intruder = rng.choice(donor["sentences"][1:4])
    keep = p["sentences"][:4]
    pos = rng.randrange(1, 5)  # never first: the opener anchors the theme
    shown = keep[:pos] + [intruder] + keep[pos:]
    key = str(pos + 1)
    context = "\n".join(f"{j+1}. {s}" for j, s in enumerate(shown))
    expl = steps(
        f"The common theme of sentences {', '.join(str(j+1) for j in range(5) if j != pos)} is {p['domain']}: "
        f"{keep[0].rstrip('.').lower()}...",
        (f"Sentence {key} is about {donor['domain']} ('{intruder[:60]}...'), which none of the other sentences develops."
         if donor is not p else
         f"Sentence {key} ('{intruder[:60]}...') is on the same broad subject but does not continue the argument: "
         f"no other sentence refers to it and it introduces an idea the paragraph never develops."),
        "Removing it leaves a paragraph whose sentences follow one another logically.",
    ) + f"\nAnswer: {key}"
    return Question(
        id=qid, section="VARC", topic="Odd Sentence Out", subtopic="odd one out", difficulty=difficulty, question_type="TITA",
        stem=("Five sentences related to a topic are given below. Four of them can be put together to form a coherent "
              "paragraph. Identify the odd sentence and key in its number."),
        options={}, answer=key, explanation=expl, concepts=["VARC-OO-01"], context=context, generator="template:varc",
        verification={"kind": "odd_one_out", "passage_id": p["id"], "donor_id": donor["id"], "sentences": shown, "odd_index": pos},
        metadata={"seed": seed, "intruder_source": "near_miss" if donor is p else "other_passage",
                  "donor_similarity": 1.0 if donor is p else round(next(h.score for h in others if h.doc_id == donor["id"]), 3)},
    )
