"""Lightweight discourse-coherence model for para-jumbles and odd-one-out items.

score(order) = sum over adjacent pairs of link(a, b)
               + opener bonus/penalty for the first sentence.
link(a, b)   = lexical cohesion (overlap of stemmed content words, which
               captures repeated referents such as 'saplings' -> 'sapling')
               + bonus when b starts with or contains an early back-reference
               ('However', 'This', 'in turn', 'therefore', pronouns).

The validator ranks *all* k! orders.  If the key is not the top order, or an
alternative scores within `margin` of it, the item is routed to human review
as potentially ambiguous.  The model is deliberately simple and transparent;
it is a triage signal, not a judge (see docs: limitations).
"""
from __future__ import annotations

import itertools
import re

from ..generators.varc import BACKREF_RE, MID_MARKERS, STOP, _stem


def _content(s: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[A-Za-z']+", s)} - STOP


def link(a: str, b: str) -> float:
    ca, cb = _content(a), _content(b)
    overlap = len(ca & cb) / (len(cb) ** 0.5 + 1e-9) if cb else 0.0
    bonus = 0.0
    if BACKREF_RE.match(b):
        bonus += 0.6
    elif MID_MARKERS.search(" ".join(b.split()[:8])):
        bonus += 0.3
    return overlap + bonus


def opener_score(s: str) -> float:
    if BACKREF_RE.match(s):
        return -1.0
    if MID_MARKERS.search(" ".join(s.split()[:6])):
        return -0.4
    return 0.3


def order_score(sents: list[str], order: tuple[int, ...]) -> float:
    return opener_score(sents[order[0]]) + sum(link(sents[i], sents[j]) for i, j in zip(order, order[1:]))


def rank_orders(sents: list[str]) -> list[tuple[float, tuple[int, ...]]]:
    return sorted(((order_score(sents, o), o) for o in itertools.permutations(range(len(sents)))), reverse=True)


def odd_one_scores(sents: list[str]) -> list[float]:
    """Topical fit of each sentence: cosine with the centroid of the other sentences
    (hybrid TF-IDF space fitted on the passage corpus).  The intruder should be lowest."""
    import numpy as np
    from ..generators.varc import passage_index

    E = passage_index().embed(sents)
    out = []
    for k in range(len(sents)):
        rest = np.delete(E, k, axis=0).mean(0)
        out.append(float(E[k] @ rest / (np.linalg.norm(rest) + 1e-9)))
    return out
