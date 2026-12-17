"""Command-line interface.

  python -m catqgen generate --section QA --topic trains --difficulty hard -n 3
  python -m catqgen generate --backend claude --section QA --topic "Time & Work" --difficulty medium -n 2
  python -m catqgen generate --backend claude --section VARC --passage-file my_passage.txt --difficulty hard
  python -m catqgen validate outputs/generated_questions.json
  python -m catqgen build-dataset
  python -m catqgen evaluate
  python -m catqgen demo
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings

warnings.filterwarnings("ignore")


def _print_report(q, rep, verbose=False):
    flags = [f"{c.severity.upper()} {c.name}: {c.detail}" for c in rep.failed() if c.severity != "info"]
    print(f"[{rep.verdict.upper():6}] {q.id}  {q.section}/{q.topic}  target={q.difficulty} predicted={rep.predicted_difficulty}")
    for f in flags:
        print(f"           - {f}")
    if verbose:
        from .evaluation.report import question_md
        print(question_md(q))


def cmd_generate(a):
    from .schema import dump_questions
    from .validation.pipeline import Validator
    qs = []
    if a.backend == "template":
        from .generators import dilr, quant, varc
        for i in range(a.n):
            seed = a.seed + i
            if a.section == "QA":
                name = a.topic or "time_work"
                if name not in quant.TEMPLATES:
                    sys.exit(f"unknown QA template '{name}'. Choose from: {', '.join(quant.TEMPLATES)}")
                qs.append(quant.generate(name, a.difficulty, seed, f"QA-NEW-{i+1:02d}"))
            elif a.section == "DILR":
                qs += (dilr.generate_di_set(50 + i, a.difficulty, seed) if a.topic == "di"
                       else dilr.generate_arrangement_set(50 + i, a.difficulty, seed))
            else:
                gen = varc.generate_odd_one_out if a.topic == "odd" else varc.generate_parajumble
                qs.append(gen(f"VARC-NEW-{i+1:02d}", a.difficulty, seed))
    else:
        from .generators.llm_generator import generate_llm_question
        from .llm import make_client
        from .retrieval.kb import default_kb
        client = make_client(a.backend)
        kb = default_kb()
        passage = open(a.passage_file).read() if a.passage_file else None
        avoid = [q.stem for q in kb.reference if q.topic == a.topic]
        for i in range(a.n):
            try:
                q = generate_llm_question(client, kb, f"{a.section}-LLM-{i+1:02d}", a.section, a.topic or "Time & Work",
                                          a.difficulty, passage, avoid)
            except Exception as e:  # keep going: one bad generation should not stop a batch
                print(f"generation {i+1} failed: {e}", file=sys.stderr)
                continue
            avoid.append(q.stem)
            qs.append(q)
    judge = None
    if a.judge:
        from .llm import make_client
        judge = make_client(a.judge)
    v = Validator(judge_client=judge)
    reports = [v.validate(q) for q in qs]
    for q, r in zip(qs, reports):
        _print_report(q, r, a.verbose)
    if a.out:
        dump_questions(qs, a.out)
        with open(a.out.replace(".json", "_validation.json"), "w") as f:
            json.dump([r.to_dict() for r in reports], f, indent=1)
        print(f"wrote {len(qs)} questions to {a.out}")


def cmd_validate(a):
    from .schema import load_questions
    from .validation.pipeline import Validator
    judge = None
    if a.judge:
        from .llm import make_client
        judge = make_client(a.judge)
    v = Validator(judge_client=judge)
    qs = load_questions(a.path)
    reports = [v.validate(q) for q in qs]
    for q, r in zip(qs, reports):
        _print_report(q, r)
    from collections import Counter
    print("verdicts:", dict(Counter(r.verdict for r in reports)))


def cmd_build(a):
    from .dataset import build_dataset
    from .schema import dump_questions
    qs = build_dataset()
    dump_questions(qs, a.out)
    print(f"wrote {len(qs)} questions to {a.out}")


def cmd_evaluate(a):
    from .evaluation.run import main as run
    r = run()
    d = r["dataset"]
    print(f"items: {d['n_items']}  verdicts: {d['verdicts']}")
    print("answer keys verified:", {s: v["rate"] for s, v in d["answer_key_verified"].items()})
    print("fault injection detection:", r["fault_injection"]["overall_detection_rate"],
          " clean flagged:", r["fault_injection"]["clean_items_flagged_rate"])
    print("difficulty accuracy (dataset / unseen templates):", r["difficulty"]["dataset_accuracy"],
          "/", r["difficulty"]["leave_one_template_out_accuracy"])
    print("concept retrieval R@1:", r["retrieval"]["concept_recall@1"])
    print("see outputs/evaluation_report.md")


def cmd_demo(a):
    """Generate one item per section, corrupt it, and show the validator catching it."""
    import copy
    from .generators import dilr, quant, varc
    from .validation.pipeline import Validator
    v = Validator()
    print("== 1. Generate and validate one item per section ==")
    items = [quant.generate("trains", "hard", 7, "DEMO-QA"), dilr.generate_arrangement_set(77, "hard", 7)[0],
             varc.generate_parajumble("DEMO-VARC", "medium", 7)]
    for q in items:
        _print_report(q, v.validate(q, register=False), verbose=a.verbose)
    print("\n== 2. Inject faults and re-validate ==")
    bad = copy.deepcopy(items[0]); bad.id = "DEMO-QA~wrong_key"
    bad.answer = next(k for k in "ABCD" if k != items[0].answer)
    _print_report(bad, v.validate(bad, register=False))
    amb = copy.deepcopy(items[1]); amb.id = "DEMO-DILR~clue_removed"
    amb.verification["clues"] = amb.verification["clues"][1:]
    _print_report(amb, v.validate(amb, register=False))
    dup = copy.deepcopy(v.kb.reference[0]); dup.id = "DEMO-DUP"
    dup.stem = "Working alone, A needs 12 days to complete a job while B needs 18 days. How many days will the two take if they work together?"
    _print_report(dup, v.validate(dup, register=False))


def main(argv=None):
    p = argparse.ArgumentParser(prog="catqgen", description="CAT question generation and validation")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate and validate new questions")
    g.add_argument("--backend", choices=["template", "claude", "groq", "openai", "replay"], default="template")
    g.add_argument("--section", choices=["QA", "DILR", "VARC"], default="QA")
    g.add_argument("--topic", help="QA template name (template backend), 'di'/'arrangement' (DILR), 'odd'/'jumble' (VARC), or a free-text topic for LLM backends")
    g.add_argument("--difficulty", choices=["easy", "medium", "hard"], default="medium")
    g.add_argument("-n", type=int, default=1)
    g.add_argument("--seed", type=int, default=1000)
    g.add_argument("--passage-file", help="VARC reading comprehension: passage text file (LLM backends)")
    g.add_argument("--judge", choices=["claude", "groq", "openai", "replay"], help="also run the LLM blind-solve judge")
    g.add_argument("--out")
    g.add_argument("-v", "--verbose", action="store_true")
    g.set_defaults(fn=cmd_generate)
    v = sub.add_parser("validate", help="validate a JSON file of questions")
    v.add_argument("path")
    v.add_argument("--judge", choices=["claude", "groq", "openai", "replay"])
    v.set_defaults(fn=cmd_validate)
    b = sub.add_parser("build-dataset", help="write the seeded sample dataset")
    b.add_argument("--out", default="outputs/generated_questions.json")
    b.set_defaults(fn=cmd_build)
    e = sub.add_parser("evaluate", help="run the full evaluation and write outputs/")
    e.set_defaults(fn=cmd_evaluate)
    d = sub.add_parser("demo", help="short end-to-end demonstration")
    d.add_argument("-v", "--verbose", action="store_true")
    d.set_defaults(fn=cmd_demo)
    a = p.parse_args(argv)
    a.fn(a)
