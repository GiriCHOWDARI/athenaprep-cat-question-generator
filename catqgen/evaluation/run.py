"""End-to-end evaluation.  Writes outputs/evaluation_results.json and outputs/evaluation_report.md.

Sections:
  1. Dataset validation        - verdicts and failed checks for the generated set
  2. Answer accuracy           - share of keys confirmed by an independent route
  3. Explanation quality       - automatic rubric E1-E5 (+ expert review if present)
  4. Difficulty classification - in-distribution, leave-one-template-out, reference-bank LOO
  5. Retrieval quality         - concept retrieval Recall@k / MRR, exemplar topic precision
  6. Duplicate detection       - labelled pairs, threshold sweep
  7. Fault injection           - detection rate per failure mode + false-positive rate on clean items
"""
from __future__ import annotations

import json
import random
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from ..dataset import build_dataset
from ..paths import DATA, OUTPUTS
from ..retrieval.kb import default_kb
from ..schema import DIFFICULTIES, Question, dump_questions
from ..validation.difficulty import DifficultyClassifier, calibration_pool, features
from ..validation.duplicates import DuplicateDetector, compare_text, mask_numbers, multiset_jaccard, numeric_signature
from ..validation.pipeline import Validator
from .faults import EXPECTED, ITEM_FAULTS, duplicate_faults

warnings.filterwarnings("ignore")


def _verification_method(q: Question) -> str:
    k = (q.verification or {}).get("kind")
    return {"quant_template": "independent solver (simulation / brute force / sympy)",
            "llm": "executed solution_code (program-of-thought)" if q.section == "QA" else "evidence support (retrieval)",
            "dilr_arrangement": "brute-force constraint solver", "dilr_table": "recomputed from data table",
            "parajumble": "provenance (source order)", "odd_one_out": "provenance + topic attribution"}.get(k, "none")


def eval_dataset(qs, validator):
    reports = [validator.validate(q) for q in qs]
    verdicts = Counter(r.verdict for r in reports)
    failed = Counter(c.name for r in reports for c in r.failed() if c.severity != "info")
    by_section = defaultdict(Counter)
    for q, r in zip(qs, reports):
        by_section[q.section][r.verdict] += 1
    acc = defaultdict(lambda: [0, 0])
    methods = Counter()
    for q, r in zip(qs, reports):
        ak = [c for c in r.checks if c.name == "answer_key"]
        ok = bool(ak) and all(c.passed for c in ak)
        acc[q.section][0] += ok
        acc[q.section][1] += 1
        methods[_verification_method(q)] += 1
    rub = defaultdict(list)
    for q, r in zip(qs, reports):
        rub[q.section].append(r.scores)
    rubric = {s: {k: round(float(np.mean([x[k] for x in v])), 3) for k in v[0]} for s, v in rub.items()}
    rubric["ALL"] = {k: round(float(np.mean([r.scores[k] for r in reports])), 3) for k in reports[0].scores}
    return reports, {
        "n_items": len(qs),
        "by_section": {s: sum(c.values()) for s, c in by_section.items()},
        "by_difficulty": dict(Counter(q.difficulty for q in qs)),
        "verdicts": dict(verdicts), "verdicts_by_section": {s: dict(c) for s, c in by_section.items()},
        "non_info_failed_checks": dict(failed),
        "answer_key_verified": {s: {"verified": a, "total": t, "rate": round(a / t, 3)} for s, (a, t) in acc.items()},
        "verification_methods": dict(methods),
        "explanation_rubric": rubric,
    }


def eval_difficulty(qs, kb):
    pool = calibration_pool()
    ref = kb.reference
    clf = DifficultyClassifier.default(ref)
    y_true = [q.difficulty for q in qs]
    y_pred = [clf.predict(q) for q in qs]
    cm = [[sum(1 for t, p in zip(y_true, y_pred) if t == a and p == b) for b in DIFFICULTIES] for a in DIFFICULTIES]
    in_dist = float(np.mean([t == p for t, p in zip(y_true, y_pred)]))
    off_by_two = float(np.mean([abs(DIFFICULTIES.index(t) - DIFFICULTIES.index(p)) == 2 for t, p in zip(y_true, y_pred)]))
    # leave-one-template-out
    train = ref + pool
    groups = [q.metadata.get("template") or q.topic for q in train]
    hits = []
    for g in sorted(set(groups)):
        tr = [q for q, gg in zip(train, groups) if gg != g]
        te = [q for q, gg in zip(train, groups) if gg == g]
        m = DifficultyClassifier().fit(tr)
        hits += [m.predict(q) == q.difficulty for q in te]
    # reference-bank leave-one-out (train on pool + other reference items)
    loo = []
    for i, q in enumerate(ref):
        m = DifficultyClassifier().fit(pool + ref[:i] + ref[i + 1:])
        loo.append(m.predict(q) == q.difficulty)
    per_section = {}
    for s in ("QA", "DILR", "VARC"):
        idx = [i for i, q in enumerate(qs) if q.section == s]
        per_section[s] = round(float(np.mean([y_true[i] == y_pred[i] for i in idx])), 3)
    return {
        "dataset_accuracy": round(in_dist, 3), "dataset_accuracy_by_section": per_section,
        "dataset_off_by_two_rate": round(off_by_two, 3), "confusion_matrix": {"labels": list(DIFFICULTIES), "rows_true_cols_pred": cm},
        "leave_one_template_out_accuracy": round(float(np.mean(hits)), 3), "loto_n": len(hits),
        "reference_bank_loo_accuracy": round(float(np.mean(loo)), 3), "reference_n": len(loo),
        "chance_accuracy": 0.333,
        "feature_importance": dict(sorted(zip(
            __import__("catqgen.validation.difficulty", fromlist=["FEATURES"]).FEATURES,
            [round(float(x), 3) for x in clf.model.feature_importances_]), key=lambda kv: -kv[1])[:8]),
    }


def eval_retrieval(qs, kb):
    items = [q for q in list(kb.reference) + list(qs) if q.concepts]
    r1 = r3 = 0
    rr = []
    for q in items:
        hits = kb.retrieve_concepts((q.context or "")[:400] + "\n" + q.stem, k=5, section=q.section)
        ids = [h.doc_id for h in hits]
        rank = next((i + 1 for i, d in enumerate(ids) if d in q.concepts), None)
        r1 += rank == 1
        r3 += rank is not None and rank <= 3
        rr.append(1 / rank if rank else 0.0)
    # exemplar retrieval: are the few-shot examples on the same topic?
    prec, p1, avail = [], [], []
    for q in qs:
        ex = kb.retrieve_examples(q.stem, k=2, section=q.section)
        prec += [h.payload["topic"] == q.topic for h in ex]
        if ex:
            p1.append(ex[0].payload["topic"] == q.topic)
        avail.append(any(r.topic == q.topic for r in kb.reference))
    # unrestricted retrieval (no section filter) as an ablation
    r1_nofilter = 0
    for q in items:
        hits = kb.retrieve_concepts((q.context or "")[:400] + "\n" + q.stem, k=1)
        r1_nofilter += bool(hits) and hits[0].doc_id in q.concepts
    return {"n_queries": len(items), "concept_recall@1": round(r1 / len(items), 3), "concept_recall@3": round(r3 / len(items), 3),
            "concept_MRR": round(float(np.mean(rr)), 3), "concept_recall@1_without_section_filter": round(r1_nofilter / len(items), 3),
            "exemplar_topic_precision@1": round(float(np.mean(p1)), 3),
            "exemplar_topic_precision@2": round(float(np.mean(prec)), 3),
            "items_whose_topic_exists_in_bank": round(float(np.mean(avail)), 3)}


def eval_duplicates(kb, rng):
    paraphrases = [json.loads(l) for l in (DATA / "eval" / "paraphrases.jsonl").read_text().splitlines() if l.strip()]
    faults = duplicate_faults(kb.reference, paraphrases, rng)
    by_id = {q.id: q for q in kb.reference}
    idx = DuplicateDetector(kb.reference).index
    midx = DuplicateDetector(kb.reference).masked
    pos_dup, pos_clone, neg, sig_neg = [], [], [], []
    for kind, item in faults:
        if kind == "number_swapped_clone":
            a, b = item
            pos_clone.append((idx.similarity(compare_text(a), compare_text(b)),
                              midx.similarity(mask_numbers(compare_text(a)), mask_numbers(compare_text(b)))))
        else:
            orig = by_id[item.id.split("~")[0]]
            pos_dup.append(idx.similarity(compare_text(item), compare_text(orig)))
    ref = kb.reference
    for i in range(len(ref)):
        for j in range(i + 1, len(ref)):
            if ref[i].section == ref[j].section:
                a, b = compare_text(ref[i]), compare_text(ref[j])
                neg.append((idx.similarity(a, b), midx.similarity(mask_numbers(a), mask_numbers(b)), ref[i].topic == ref[j].topic))
                sig_neg.append(multiset_jaccard(numeric_signature(ref[i]), numeric_signature(ref[j])) >= 0.8
                               and len(numeric_signature(ref[i])) >= 3 and ref[i].section == "QA")
    sweep = []
    for t in [0.5, 0.6, 0.65, 0.7, 0.72, 0.75, 0.8, 0.85, 0.88, 0.9, 0.95]:
        tp = sum(s >= t for s in pos_dup)
        fp = sum(s >= t for s, _, _ in neg)
        fn = len(pos_dup) - tp
        p = tp / (tp + fp) if tp + fp else 1.0
        r = tp / (tp + fn)
        sweep.append({"threshold": t, "precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r) if p + r else 0, 3)})
    from ..validation.duplicates import CLONE_THRESHOLD, DUP_THRESHOLD, NEAR_THRESHOLD
    return {
        "n_duplicate_pairs": len(pos_dup), "n_clone_pairs": len(pos_clone), "n_negative_pairs": len(neg),
        "duplicate_similarity": {"min": round(min(pos_dup), 3), "mean": round(float(np.mean(pos_dup)), 3)},
        "negative_similarity": {"max": round(max(s for s, _, _ in neg), 3), "mean": round(float(np.mean([s for s, _, _ in neg])), 3),
                                "max_same_topic": round(max((s for s, _, same in neg if same), default=0), 3)},
        "threshold_sweep_review_level": sweep,
        "thresholds_in_use": {"duplicate_reject": DUP_THRESHOLD, "near_duplicate_review": NEAR_THRESHOLD, "masked_clone_review": CLONE_THRESHOLD},
        "recall_at_reject_threshold": round(float(np.mean([s >= DUP_THRESHOLD for s in pos_dup])), 3),
        "recall_at_review_threshold": round(float(np.mean([s >= NEAR_THRESHOLD for s in pos_dup])), 3),
        "clone_recall_masked": round(float(np.mean([m >= CLONE_THRESHOLD for _, m in pos_clone])), 3) if pos_clone else None,
        "negatives_flagged_at_review_threshold": round(float(np.mean([s >= NEAR_THRESHOLD for s, _, _ in neg])), 3),
        "negatives_flagged_as_masked_clone": round(float(np.mean([m >= CLONE_THRESHOLD for _, m, _ in neg])), 3),
        "negatives_flagged_by_numeric_signature": round(float(np.mean(sig_neg)), 3),
    }


def eval_faults(qs, kb, rng):
    v = Validator(kb)
    clean = [(q, v.validate(q, register=False)) for q in qs]
    fp_rate = float(np.mean([r.verdict != "accept" for _, r in clean]))
    reject_rate = float(np.mean([r.verdict == "reject" for _, r in clean]))
    results = defaultdict(lambda: {"injected": 0, "detected": 0, "missed": []})
    for q, _ in clean:
        for name, fn in ITEM_FAULTS.items():
            m = fn(q, rng)
            if m is None:
                continue
            r = v.validate(m, register=False)
            fired = {c.name for c in r.failed() if c.severity != "info" or name == "mislabelled_difficulty"}
            if name == "mislabelled_difficulty":
                fired = {c.name for c in r.failed()}
                detected = "difficulty_label" in fired
            else:
                detected = r.verdict != "accept" and bool(fired & EXPECTED[name])
            results[name]["injected"] += 1
            results[name]["detected"] += detected
            if not detected:
                results[name]["missed"].append(m.id)
    paraphrases = [json.loads(l) for l in (DATA / "eval" / "paraphrases.jsonl").read_text().splitlines() if l.strip()]
    for kind, item in duplicate_faults(kb.reference, paraphrases, rng):
        if kind == "number_swapped_clone":
            a, b = item
            vv = Validator(kb)
            vv.validate(a)
            r = vv.validate(b, register=False)
            m_id = b.id
        else:
            r = v.validate(item, register=False)
            m_id = item.id
        detected = any(c.name == "duplicate" and not c.passed for c in r.checks)
        results[kind]["injected"] += 1
        results[kind]["detected"] += detected
        if not detected:
            results[kind]["missed"].append(m_id)
    table = {k: {**val, "detection_rate": round(val["detected"] / val["injected"], 3)} for k, val in results.items()}
    tot_i = sum(v_["injected"] for v_ in results.values())
    tot_d = sum(v_["detected"] for v_ in results.values())
    return {"clean_items_flagged_rate": round(fp_rate, 3), "clean_items_rejected_rate": round(reject_rate, 3),
            "faults": table, "overall_detection_rate": round(tot_d / tot_i, 3), "n_injected": tot_i}


def expert_review_summary(qs, reports):
    path = DATA / "eval" / "expert_review.jsonl"
    if not path.exists():
        return None
    rows = {r["id"]: r for r in (json.loads(l) for l in path.read_text().splitlines() if l.strip())}
    rev = [(q, rep, rows[q.id]) for q, rep in zip(qs, reports) if q.id in rows]
    if not rev:
        return None
    agree = [(rep.verdict == "accept") == (row["publishable"]) for _, rep, row in rev]
    return {
        "n_reviewed": len(rev),
        "key_correct_rate": round(float(np.mean([row["key_correct"] for _, _, row in rev])), 3),
        "unambiguous_rate": round(float(np.mean([row["unambiguous"] for _, _, row in rev])), 3),
        "explanation_score_mean_1to5": round(float(np.mean([row["explanation_1to5"] for _, _, row in rev])), 2),
        "difficulty_agree_rate": round(float(np.mean([row["difficulty_ok"] for _, _, row in rev])), 3),
        "publishable_rate": round(float(np.mean([row["publishable"] for _, _, row in rev])), 3),
        "validator_vs_expert_accept_agreement": round(float(np.mean(agree)), 3),
        "issues": {q.id: row["notes"] for q, _, row in rev if row.get("notes")},
    }


def main(out_dir: Path = OUTPUTS):
    out_dir.mkdir(exist_ok=True, parents=True)
    rng = random.Random(7)
    kb = default_kb()
    qs = build_dataset()
    dump_questions(qs, str(out_dir / "generated_questions.json"))
    validator = Validator(kb)
    reports, ds = eval_dataset(qs, validator)
    with open(out_dir / "validation_report.json", "w") as f:
        json.dump([r.to_dict() for r in reports], f, indent=1)
    results = {
        "dataset": ds,
        "difficulty": eval_difficulty(qs, kb),
        "retrieval": eval_retrieval(qs, kb),
        "duplicates": eval_duplicates(kb, rng),
        "fault_injection": eval_faults(qs, kb, rng),
        "expert_review": expert_review_summary(qs, reports),
    }
    with open(out_dir / "evaluation_results.json", "w") as f:
        json.dump(results, f, indent=2)
    from .report import write_markdown
    write_markdown(qs, reports, results, out_dir)
    return results


if __name__ == "__main__":
    r = main()
    print(json.dumps({k: (v if k != "dataset" else {kk: vv for kk, vv in v.items() if kk != "explanation_rubric"}) for k, v in r.items()}, indent=1)[:6000])
