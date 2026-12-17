"""Shared generate/validate operations used by the web service (app.py).

Keeps one warm Validator (knowledge base, retrieval index, duplicate index and
difficulty classifier load once, about 3 s) and exposes plain-dict functions
that the HTTP layer can call directly.
"""
from __future__ import annotations

import os
import threading
from functools import lru_cache

from .schema import DIFFICULTIES, Question

SECTIONS = ("QA", "DILR", "VARC")
MAX_N = 5
_lock = threading.Lock()


@lru_cache(maxsize=1)
def validator():
    from .validation.pipeline import Validator
    return Validator()


@lru_cache(maxsize=4)
def client(backend: str):
    from .llm import make_client
    return make_client(backend)


def live_backends() -> list[str]:
    """Backends usable right now, judged by which credentials are configured."""
    out = ["template"]
    if os.environ.get("GROQ_API_KEY"):
        out.append("groq")
    if os.environ.get("ANTHROPIC_API_KEY"):
        out.append("claude")
    if os.environ.get("OPENAI_API_KEY"):
        out.append("openai")
    return out


def options() -> dict:
    from .generators import quant
    from .llm import default_backend
    return {
        "sections": list(SECTIONS),
        "difficulties": list(DIFFICULTIES),
        "qa_templates": {k: t.topic for k, t in quant.TEMPLATES.items()},
        "dilr_topics": ["arrangement", "di"],
        "varc_topics": ["jumble", "odd", "rc (LLM backends, needs a passage)"],
        "backends": live_backends(),
        "default_backend": default_backend() if default_backend() in live_backends() else "template",
        "groq_model": os.environ.get("CATQGEN_GROQ_MODEL", "llama-3.3-70b-versatile"),
        "max_n": MAX_N,
    }


def _template_items(section: str, topic: str | None, difficulty: str, n: int, seed: int) -> list[Question]:
    from .generators import dilr, quant, varc
    qs: list[Question] = []
    for i in range(n):
        s = seed + i
        if section == "QA":
            name = topic or "time_work"
            if name not in quant.TEMPLATES:
                raise ValueError(f"unknown QA template '{name}'. Choose from: {', '.join(quant.TEMPLATES)}")
            qs.append(quant.generate(name, difficulty, s, f"QA-WEB-{s}"))
        elif section == "DILR":
            qs += (dilr.generate_di_set(50 + i, difficulty, s) if topic == "di"
                   else dilr.generate_arrangement_set(50 + i, difficulty, s))
        else:
            gen = varc.generate_odd_one_out if topic == "odd" else varc.generate_parajumble
            qs.append(gen(f"VARC-WEB-{s}", difficulty, s))
    return qs


def _llm_items(backend: str, section: str, topic: str | None, difficulty: str, n: int,
               passage: str | None, errors: list[str]) -> list[Question]:
    from .generators.llm_generator import generate_llm_question
    kb = validator().kb
    topic = topic or {"QA": "Time & Work", "DILR": "Seating arrangement", "VARC": "Reading comprehension"}[section]
    avoid = [q.stem for q in kb.reference if q.topic == topic]
    qs: list[Question] = []
    for i in range(n):
        try:
            q = generate_llm_question(client(backend), kb, f"{section}-{backend.upper()}-{i + 1:02d}", section, topic,
                                      difficulty, passage, avoid)
        except Exception as e:  # one bad generation should not sink the batch
            errors.append(f"generation {i + 1} failed: {e}")
            continue
        avoid.append(q.stem)
        qs.append(q)
    return qs


def _report(q: Question, judge: str | None) -> dict:
    v = validator()
    with _lock:  # the validator's duplicate index and judge client are shared state
        v.judge_client = client(judge) if judge else None
        try:
            rep = v.validate(q, register=False)
        finally:
            v.judge_client = None
    return rep.to_dict()


def generate(req: dict) -> dict:
    section = (req.get("section") or "QA").upper()
    difficulty = (req.get("difficulty") or "medium").lower()
    backend = req.get("backend") or "template"
    if section not in SECTIONS:
        raise ValueError(f"section must be one of {SECTIONS}")
    if difficulty not in DIFFICULTIES:
        raise ValueError(f"difficulty must be one of {DIFFICULTIES}")
    if backend not in live_backends():
        raise ValueError(f"backend '{backend}' is not available; configured: {live_backends()}")
    n = max(1, min(int(req.get("n") or 1), MAX_N))
    seed = int(req.get("seed") or 7)
    topic = (req.get("topic") or "").strip() or None
    passage = (req.get("passage") or "").strip() or None
    judge = req.get("judge") or None
    if judge and judge not in live_backends()[1:]:
        raise ValueError(f"judge '{judge}' is not available")
    errors: list[str] = []
    qs = (_template_items(section, topic, difficulty, n, seed) if backend == "template"
          else _llm_items(backend, section, topic, difficulty, n, passage, errors))
    items = [{"question": q.to_dict(), "report": _report(q, judge)} for q in qs]
    return {"backend": backend, "model": None if backend == "template" else client(backend).model,
            "items": items, "errors": errors}


def validate(payload) -> dict:
    raw = payload.get("questions", payload) if isinstance(payload, dict) else payload
    if isinstance(raw, dict):
        raw = [raw]
    judge = payload.get("judge") if isinstance(payload, dict) else None
    out = []
    for d in raw[:50]:
        q = Question.from_dict(d)
        out.append({"question": q.to_dict(), "report": _report(q, judge)})
    return {"items": out}
