"""Shared generate/validate operations used by the web service (app.py).

Keeps one warm Validator (knowledge base, retrieval index, duplicate index and
difficulty classifier load once, about 3 s) and exposes plain-dict functions
that the HTTP layer can call directly.
"""
from __future__ import annotations

import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from .schema import DIFFICULTIES, Question

SECTIONS = ("QA", "DILR", "VARC")
MAX_N = 5
_lock = threading.Lock()
# Parallel LLM calls per request. Kept low because free-tier Groq keys have tight per-minute limits.
# The shared token budget in llm.py does the real pacing; this only caps open connections.
CONCURRENCY = max(1, int(os.environ.get("CATQGEN_LLM_CONCURRENCY", "2")))


@lru_cache(maxsize=1)
def validator():
    from .validation.pipeline import Validator
    return Validator()


@lru_cache(maxsize=8)
def client(backend: str, role: str = "gen"):
    from .llm import make_client
    return make_client(backend, role)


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
        "groq_model": os.environ.get("CATQGEN_GROQ_MODEL", "openai/gpt-oss-120b"),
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
               passage: str | None, errors: list[str], judge: str | None = None) -> list[tuple[Question, list | None]]:
    """Generate n items in parallel; when a judge is set, blind-solve each item as soon as it exists.

    Sequential calls (n generations + 3 judge samples each) took over a minute for n=5, past the
    AppSail gateway limit, so the calls overlap here and the UI runs long batches as background jobs.
    """
    from .generators.llm_generator import generate_llm_question
    from .validation.llm_judge import llm_judge
    kb = validator().kb
    topic = topic or {"QA": "Time & Work", "DILR": "Seating arrangement", "VARC": "Reading comprehension"}[section]
    avoid = [q.stem for q in kb.reference if q.topic == topic]

    def one(i: int):
        try:
            q = generate_llm_question(client(backend), kb, f"{section}-{backend.upper()}-{i + 1:02d}", section, topic,
                                      difficulty, passage, avoid, variant=(i + 1, n))
        except Exception as e:  # one bad generation should not sink the batch
            errors.append(f"generation {i + 1} failed: {e}")
            return None
        jc = None
        if judge and q.options is not None:
            jc = llm_judge(q, client(judge, "judge"), validator().judge_samples)
        return q, jc

    with ThreadPoolExecutor(max_workers=min(CONCURRENCY, n)) as ex:
        return [r for r in ex.map(one, range(n)) if r is not None]


def _report(q: Question, judge: str | None, judge_checks: list | None = None) -> dict:
    v = validator()
    if judge and judge_checks is None:
        from .validation.llm_judge import llm_judge
        judge_checks = llm_judge(q, client(judge, "judge"), v.judge_samples)  # outside the lock: slow network calls
    with _lock:  # the validator's duplicate index is shared state
        rep = v.validate(q, register=False, judge_checks=judge_checks)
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
    if backend == "template":
        pairs = [(q, None) for q in _template_items(section, topic, difficulty, n, seed)]
        if judge:  # template items: run the judge for all of them in parallel too
            from .validation.llm_judge import llm_judge
            with ThreadPoolExecutor(max_workers=CONCURRENCY) as ex:
                jcs = list(ex.map(lambda q: llm_judge(q, client(judge, "judge"), validator().judge_samples), [q for q, _ in pairs]))
            pairs = [(q, jc) for (q, _), jc in zip(pairs, jcs)]
    else:
        pairs = _llm_items(backend, section, topic, difficulty, n, passage, errors, judge)
    items = [{"question": q.to_dict(), "report": _report(q, judge, jc)} for q, jc in pairs]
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


# ---- background jobs: the UI uses these so a long batch never hits the HTTP gateway's time limit ----
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()
JOB_TTL = 3600


def start_job(req: dict) -> str:
    """Validate the request now (so bad input still fails fast), then run generate() in a thread."""
    section = (req.get("section") or "QA").upper()
    backend = req.get("backend") or "template"
    if section not in SECTIONS:
        raise ValueError(f"section must be one of {SECTIONS}")
    if backend not in live_backends():
        raise ValueError(f"backend '{backend}' is not available; configured: {live_backends()}")
    jid = uuid.uuid4().hex
    now = time.time()
    with _jobs_lock:
        for k in [k for k, j in _jobs.items() if now - j["created"] > JOB_TTL]:
            del _jobs[k]
        _jobs[jid] = {"status": "running", "created": now}

    def run():
        try:
            res = {"status": "done", "result": generate(req)}
        except ValueError as e:
            res = {"status": "error", "error": str(e), "code": 400}
        except Exception as e:  # upstream LLM errors
            res = {"status": "error", "error": f"{type(e).__name__}: {e}", "code": 502}
        with _jobs_lock:
            if jid in _jobs:
                _jobs[jid].update(res, finished=time.time())

    threading.Thread(target=run, daemon=True).start()
    return jid


def job(jid: str) -> dict | None:
    with _jobs_lock:
        j = _jobs.get(jid)
        if j is None:
            return None
        out = {k: v for k, v in j.items() if k != "created"}
    out["elapsed_s"] = round((out.get("finished") or time.time()) - j["created"], 1)
    out.pop("finished", None)
    return out
