"""Duplicate and near-duplicate detection against the reference bank and within a batch.

Three signals, from cheapest to most semantic:
  1. exact fingerprint   - SHA-1 of normalised full text (copy-paste duplicates).
  2. surface similarity  - cosine in the hybrid word+char TF-IDF space, FAISS search.
                           Catches paraphrases that keep most wording.
  3. isomorphic clone    - same cosine after masking every number with '#'.
                           Catches 'same question, new numbers' clones, which
                           add no practice value even though the text differs.
  4. numeric signature   - same multiset of numbers (stem + options) in a QA item,
                           >= 3 numbers, Jaccard >= 0.8.  Catches heavy
                           rewording of the *same* problem ('factors' vs 'divisors'),
                           which a lexical embedding misses.

Items in the same DILR/RC set legitimately share a context, so for them only
the stem + options are compared.
Thresholds were tuned on the labelled pairs in evaluation/duplicate_pairs
(see evaluation report: threshold sweep).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..retrieval.index import HybridIndex
from ..schema import Question

DUP_THRESHOLD = 0.88       # >= : duplicate  -> reject
NEAR_THRESHOLD = 0.72      # >= : near duplicate -> review
CLONE_THRESHOLD = 0.93     # masked-number similarity -> review as isomorphic clone


def numeric_signature(q: Question) -> list[str]:
    text = q.stem + " " + " ".join(q.options.values())
    return sorted(re.findall(r"\d+(?:\.\d+)?", text))


def multiset_jaccard(a: list[str], b: list[str]) -> float:
    from collections import Counter
    ca, cb = Counter(a), Counter(b)
    inter = sum((ca & cb).values())
    union = sum((ca | cb).values())
    return inter / union if union else 0.0


def mask_numbers(t: str) -> str:
    return re.sub(r"\d+(?:\.\d+)?", "#", t)


def distinctive_context(ctx: str) -> str:
    """For numbered contexts (DILR clue lists, jumbled sentences) keep only the numbered
    lines; the shared set-up boilerplate would otherwise dominate the similarity."""
    numbered = re.findall(r"^\d+\.\s.*$", ctx, re.M)
    return "\n".join(numbered) if len(numbered) >= 3 else ctx


def compare_text(q: Question, include_context: bool = True) -> str:
    opts = "\n".join(f"{k}) {v}" for k, v in sorted(q.options.items()))
    ctx = distinctive_context(q.context or "") if include_context else ""
    return "\n".join(x for x in (ctx, q.stem, opts) if x)


@dataclass
class DupHit:
    other_id: str
    kind: str      # exact | duplicate | near_duplicate | isomorphic_clone
    score: float


class DuplicateDetector:
    def __init__(self, reference: list[Question]):
        self.reference = list(reference)
        self.seen: list[Question] = []
        self._fit()

    def _fit(self):
        corpus = self.reference + self.seen
        texts = [compare_text(q) for q in corpus] or ["empty"]
        self.index = HybridIndex(word_weight=0.5, char_weight=0.5).fit([q.id for q in corpus] or ["_"], texts,
                                                                       [{"q": q} for q in corpus] or [{}])
        self.masked = HybridIndex(word_weight=0.5, char_weight=0.5).fit([q.id for q in corpus] or ["_"],
                                                                        [mask_numbers(t) for t in texts],
                                                                        [{"q": q} for q in corpus] or [{}])

    def add(self, q: Question):
        self.seen.append(q)
        self._fit()

    def check(self, q: Question, k: int = 5) -> list[DupHit]:
        hits: list[DupHit] = []
        fp = q.fingerprint()
        same_set = q.metadata.get("set_id")
        for other in self.reference + self.seen:
            if other.id != q.id and other.fingerprint() == fp:
                hits.append(DupHit(other.id, "exact", 1.0))
        for h in self.index.search(compare_text(q), k=k):
            o: Question = h.payload["q"]
            if o.id == q.id:
                continue
            score = h.score
            if same_set and o.metadata.get("set_id") == same_set:
                score = self.index.similarity(compare_text(q, False), compare_text(o, False))
            if score >= DUP_THRESHOLD:
                hits.append(DupHit(o.id, "duplicate", score))
            elif score >= NEAR_THRESHOLD:
                hits.append(DupHit(o.id, "near_duplicate", score))
        sig = numeric_signature(q)
        if len(sig) >= 3 and q.section == "QA":
            for o in self.reference + self.seen:
                if o.id == q.id or o.section != q.section or any(x.other_id == o.id for x in hits):
                    continue
                if same_set and o.metadata.get("set_id") == same_set:
                    continue
                j = multiset_jaccard(sig, numeric_signature(o))
                if j >= 0.8:
                    hits.append(DupHit(o.id, "numeric_signature_match", j))
        for h in self.masked.search(mask_numbers(compare_text(q)), k=k):
            o = h.payload["q"]
            if o.id == q.id or (same_set and o.metadata.get("set_id") == same_set):
                continue
            if h.score >= CLONE_THRESHOLD and not any(x.other_id == o.id for x in hits):
                hits.append(DupHit(o.id, "isomorphic_clone", h.score))
        return hits
