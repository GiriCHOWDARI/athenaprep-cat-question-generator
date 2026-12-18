"""Retrieval-augmented LLM question generator.

Flow for one request (section, topic, difficulty):
  1. Retrieve the top concept notes for the topic from the knowledge base
     (formulas / techniques) -> grounding context.
  2. Retrieve 1-2 verified reference questions of the same topic -> style and
     difficulty exemplars (few-shot).
  3. Ask the model for a JSON object that follows the project schema, and in
     addition:
        * QA:   `solution_code`, a self-contained Python `solve()` that returns
                the numeric answer (program-of-thought); the validator executes
                it in a sandbox and compares with the key.
        * VARC: `evidence`, verbatim passage spans that justify the key; the
                validator checks the spans exist and support the key option.
        * DILR: `constraints`, a machine-readable restatement where possible.
  4. Parse -> `Question`; never trust the model's own claim of correctness.
     Everything goes through `catqgen.validation`.
"""
from __future__ import annotations

import json
from typing import Any

from ..llm import LLMClient, extract_json
from ..retrieval.kb import KnowledgeBase
from ..schema import Question

SYSTEM = """You are a senior CAT (Common Admission Test, India) paper setter.
You write original exam questions that are unambiguous, have exactly one correct answer, and are
calibrated to the requested difficulty. You never copy the reference examples; they only show the
format and level. Return only one JSON object, with no commentary."""

DIFFICULTY_GUIDE = {
    "easy": "one concept, 1-2 reasoning steps, friendly numbers; a well-prepared student solves it in under 1 minute.",
    "medium": "one or two concepts, 3-4 steps, at least one tempting trap option; about 2 minutes.",
    "hard": "combines concepts or adds a twist (a restriction, an indirect condition), 4+ steps, traps built from typical mistakes; about 3 minutes.",
}

SCHEMA_QA = """{
  "topic": str, "subtopic": str, "difficulty": "easy|medium|hard",
  "question_type": "MCQ" or "TITA",
  "stem": str,
  "options": {"A": str, "B": str, "C": str, "D": str}   (empty {} for TITA),
  "answer": "A|B|C|D" for MCQ, or the exact numeric value for TITA,
  "explanation": "Step 1: ...\\nStep 2: ...\\nAnswer: ...",
  "distractor_rationale": {"A": "...", ...}   (which mistake leads to each wrong option),
  "solution_code": "def solve():\\n    ...\\n    return <number>"   (pure Python, standard library only, fractions allowed)
}"""

SCHEMA_VARC_RC = """{
  "topic": "Reading Comprehension", "subtopic": "main idea|inference|detail|tone", "difficulty": "easy|medium|hard",
  "question_type": "MCQ", "stem": str, "options": {"A": str, "B": str, "C": str, "D": str}, "answer": "A|B|C|D",
  "explanation": "Step 1: ...\\nAnswer: ...",
  "evidence": [verbatim sentences or phrases copied from the passage that prove the answer],
  "distractor_rationale": {"A": "...", ...}
}"""


def build_prompt(kb: KnowledgeBase, section: str, topic: str, difficulty: str, passage: str | None = None,
                 avoid: list[str] | None = None, variant: tuple[int, int] | None = None) -> tuple[str, dict[str, Any]]:
    query = f"{section} {topic}"
    concepts = kb.retrieve_concepts(query, k=3, section=section)
    examples = kb.retrieve_examples(query, k=2, section=section, topic=topic) or kb.retrieve_examples(query, k=2, section=section)
    ctx = "\n".join(f"- [{h.doc_id}] {h.payload['title']}: {h.payload['text']}" for h in concepts)
    ex = "\n\n".join(json.dumps({k: h.payload[k] for k in ("stem", "options", "answer", "explanation", "difficulty", "context") if h.payload.get(k)},
                                ensure_ascii=False) for h in examples)
    schema = SCHEMA_VARC_RC if (section == "VARC" and passage) else SCHEMA_QA
    parts = [
        f"Write ONE new {section} question on the topic '{topic}' at {difficulty.upper()} difficulty.",
        f"Difficulty means: {DIFFICULTY_GUIDE[difficulty]}",
        "Verified concept notes you must apply correctly (cite their ids in your reasoning):", ctx,
        "Reference questions (format and level only; do NOT reuse their numbers, wording or scenario):", ex,
    ]
    if passage:
        parts += ["Passage the question must be based on:", passage]
    if avoid:
        parts += ["Do not produce anything similar to these existing stems:", "\n".join(f"- {a}" for a in avoid[:10])]
    if variant and variant[1] > 1:
        # Items of a batch are generated in parallel, so they cannot see each other's stems.
        i, n = variant
        parts += [f"This is item {i} of a set of {n} written at the same time. Use a scenario, sub-topic angle and numbers "
                  f"that the other {n - 1} items are unlikely to use (make item {i} distinctive)."]
    parts += [
        "Rules: exactly one option is correct; options are distinct and of similar length and form; no 'all/none of the above'; "
        "state units and rounding explicitly; every number in the explanation must be arithmetically correct.",
        "Return JSON with exactly this shape:", schema,
    ]
    meta = {"retrieved_concepts": [h.doc_id for h in concepts], "exemplars": [h.doc_id for h in examples]}
    return "\n\n".join(parts), meta


def generate_llm_question(client: LLMClient, kb: KnowledgeBase, qid: str, section: str, topic: str, difficulty: str,
                          passage: str | None = None, avoid: list[str] | None = None,
                          variant: tuple[int, int] | None = None) -> Question:
    prompt, meta = build_prompt(kb, section, topic, difficulty, passage, avoid, variant)
    raw = client.complete(SYSTEM, prompt)
    d = extract_json(raw)
    return question_from_llm_json(d, qid, section, difficulty, client.model, passage, meta)


def question_from_llm_json(d: dict, qid: str, section: str, difficulty: str, model: str, passage: str | None,
                           meta: dict | None = None) -> Question:
    verification: dict[str, Any] = {"kind": "llm"}
    if d.get("solution_code"):
        verification["solution_code"] = d["solution_code"]
    if d.get("evidence"):
        verification["evidence"] = d["evidence"]
    return Question(
        id=qid, section=section, topic=d.get("topic", ""), subtopic=d.get("subtopic", ""),
        difficulty=d.get("difficulty", difficulty), question_type=d.get("question_type", "MCQ"),
        stem=d["stem"], options=d.get("options", {}) or {}, answer=str(d["answer"]), explanation=d.get("explanation", ""),
        concepts=(meta or {}).get("retrieved_concepts", [])[:2] if section != "VARC" else ["VARC-RC-01"],
        context=passage, generator=f"llm:{model}", verification=verification,
        metadata={**(meta or {}), "distractor_rationale": d.get("distractor_rationale", {})},
    )
