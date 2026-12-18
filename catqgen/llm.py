"""Thin LLM client layer so generation / judging can run on Claude, Groq, OpenAI or a replay cache.

The pipeline only needs `complete(system, prompt) -> str`.  Every response is
appended to a JSONL cache keyed by a hash of (model, system, prompt), which
makes runs reproducible and lets tests replay real outputs offline.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Protocol

from .paths import ROOT

_cache_lock = threading.Lock()


class LLMClient(Protocol):
    model: str

    def complete(self, system: str, prompt: str, max_tokens: int = 4000) -> str: ...


def _key(model: str, system: str, prompt: str) -> str:
    return hashlib.sha256(f"{model}\n{system}\n{prompt}".encode()).hexdigest()[:24]


class CachedClient:
    """Wraps any client with a JSONL response cache (also the replay source for tests)."""

    def __init__(self, inner: "LLMClient | None", cache_path: "Path | str | None" = None, model: str | None = None):
        self.inner = inner
        self.model = inner.model if inner else (model or "replay")
        # CATQGEN_LLM_CACHE lets read-only deployments (e.g. Catalyst AppSail) point the cache at /tmp
        self.path = Path(cache_path or os.environ.get("CATQGEN_LLM_CACHE") or ROOT / "outputs" / "llm_cache.jsonl")
        self.cache: dict[str, str] = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.cache[rec["key"]] = rec["response"]

    def complete(self, system: str, prompt: str, max_tokens: int = 4000) -> str:
        k = _key(self.model, system, prompt)
        if k in self.cache:
            return self.cache[k]
        if self.inner is None:
            raise KeyError("No cached response and no live LLM client configured")
        out = self.inner.complete(system, prompt, max_tokens)
        with _cache_lock:  # the web service calls the LLM from several threads at once
            self.cache[k] = out
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"key": k, "model": self.model, "response": out}) + "\n")
        return out


class AnthropicClient:
    """Claude via the official Anthropic SDK.

    Credentials: `ant auth login` (or set ANTHROPIC_API_KEY).  Model defaults to
    Claude Opus 5.5; override with CATQGEN_MODEL.  Thinking is adaptive on this
    model and effort is set explicitly.  Server-side refusal fallbacks are
    enabled so a rare policy decline is retried on the fallback model.
    """

    def __init__(self, model: str | None = None, effort: str = "high"):
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model or os.environ.get("CATQGEN_MODEL", "claude-opus-5-5")
        self.effort = effort

    def complete(self, system: str, prompt: str, max_tokens: int = 16000) -> str:
        with self.client.beta.messages.stream(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            output_config={"effort": self.effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            msg = stream.get_final_message()
        if msg.stop_reason == "refusal":
            raise RuntimeError("The model declined this request")
        return "".join(b.text for b in msg.content if b.type == "text")


class OpenAIClient:
    """Optional alternative backend (pip install openai; set OPENAI_API_KEY)."""

    def __init__(self, model: str | None = None):
        from openai import OpenAI

        self.client = OpenAI()
        self.model = model or os.environ.get("CATQGEN_OPENAI_MODEL", "gpt-4o")

    def complete(self, system: str, prompt: str, max_tokens: int = 4000) -> str:
        r = self.client.chat.completions.create(
            model=self.model, max_tokens=max_tokens,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        )
        return r.choices[0].message.content or ""


class TokenBudget:
    """Client-side tokens-per-minute throttle shared by every thread in the process.

    Groq's free (on_demand) tier allows 8,000 tokens per minute for openai/gpt-oss-120b, and one
    generation uses about 2-3k.  Each call reserves an estimate before it is sent, waits while the
    last 60 s would go over the limit, and then records what the call really used.
    """

    def __init__(self, tpm: int, window: float = 60.0):
        self.tpm, self.window = tpm, window
        self.events: list[list[float]] = []  # [timestamp, tokens]
        self.blocked_until = 0.0
        self.cv = threading.Condition()

    def _used(self, now: float) -> float:
        self.events = [e for e in self.events if now - e[0] < self.window]
        return sum(e[1] for e in self.events)

    def acquire(self, est: int) -> list[float]:
        import time
        with self.cv:
            while True:
                now = time.time()
                used = self._used(now)
                if now >= self.blocked_until and (used + est <= self.tpm or not self.events):
                    ev = [now, float(est)]
                    self.events.append(ev)
                    return ev
                wait = self.blocked_until - now if now < self.blocked_until else (
                    self.events[0][0] + self.window - now if self.events else 1.0)
                self.cv.wait(timeout=max(0.2, min(wait, 30.0)))

    def settle(self, ev: list[float], actual: int | None) -> None:
        with self.cv:
            if actual:
                ev[1] = float(actual)
            self.cv.notify_all()

    def pause(self, seconds: float) -> None:
        import time
        with self.cv:
            self.blocked_until = max(self.blocked_until, time.time() + seconds)


def _retry_after(err) -> float:
    """Seconds to wait from a 429: the retry-after header, else Groq's 'try again in 1m2.5s' text."""
    import re
    try:
        h = err.response.headers.get("retry-after")
        if h:
            return float(h)
    except Exception:
        pass
    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)(ms|s)", str(err))
    if m:
        secs = float(m.group(2)) / (1000 if m.group(3) == "ms" else 1)
        return secs + 60 * int(m.group(1) or 0)
    return 10.0


_groq_budget: TokenBudget | None = None
_budget_lock = threading.Lock()


def groq_budget() -> TokenBudget:
    global _groq_budget
    with _budget_lock:
        if _groq_budget is None:
            tpm = int(os.environ.get("CATQGEN_GROQ_TPM", "8000"))
            _groq_budget = TokenBudget(int(tpm * 0.9))  # headroom for estimation error
        return _groq_budget


class GroqClient(OpenAIClient):
    """Groq via its OpenAI-compatible endpoint (fast open-weight models).

    Credentials: GROQ_API_KEY (never commit it; on Catalyst set it as an
    AppSail environment variable).  Model defaults to openai/gpt-oss-120b (Groq retired
    llama-3.3-70b-versatile in Aug 2026); override with CATQGEN_GROQ_MODEL.  JSON mode is
    requested because every generator/judge prompt asks for one JSON object.

    Rate limits: calls go through a shared tokens-per-minute budget (CATQGEN_GROQ_TPM, default
    8000 = free tier), and a 429 waits for the time Groq asks for and retries (up to
    CATQGEN_LLM_RETRIES, default 8).  `reasoning_effort` (low/medium/high) applies to gpt-oss
    models; the blind-solve judge uses "low", which cuts its token use a lot.
    """

    BASE_URL = "https://api.groq.com/openai/v1"
    OUTPUT_ESTIMATE = {"low": 700, "medium": 1500, "high": 3000, None: 1500}

    def __init__(self, model: str | None = None, api_key: str | None = None, reasoning_effort: str | None = None):
        from openai import OpenAI

        key = api_key or os.environ.get("GROQ_API_KEY")
        if not key:
            raise RuntimeError("GROQ_API_KEY is not set")
        # Retries are handled below (rate limits need longer waits than the SDK's backoff).
        self.client = OpenAI(api_key=key, base_url=os.environ.get("GROQ_BASE_URL", self.BASE_URL),
                             max_retries=0, timeout=120.0)
        self.model = model or os.environ.get("CATQGEN_GROQ_MODEL", "openai/gpt-oss-120b")
        self.reasoning_effort = reasoning_effort if "gpt-oss" in self.model else None
        self.retries = int(os.environ.get("CATQGEN_LLM_RETRIES", "8"))
        self.budget = groq_budget()

    def _create(self, msgs, max_tokens: int, json_mode: bool):
        kw = dict(model=self.model, max_tokens=max_tokens, temperature=0.4, messages=msgs)
        if json_mode:
            kw["response_format"] = {"type": "json_object"}
        if self.reasoning_effort:
            kw["reasoning_effort"] = self.reasoning_effort
        return self.client.chat.completions.create(**kw)

    def _call(self, msgs, max_tokens: int, json_mode: bool):
        import time
        from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError
        est = sum(len(m["content"]) for m in msgs) // 3 + self.OUTPUT_ESTIMATE.get(self.reasoning_effort, 1500)
        for attempt in range(self.retries + 1):
            ev = self.budget.acquire(est)
            try:
                r = self._create(msgs, max_tokens, json_mode)
            except RateLimitError as e:
                wait = _retry_after(e) + 0.5
                self.budget.pause(wait)
                self.budget.settle(ev, None)
                if attempt == self.retries:
                    raise
                time.sleep(wait)
                continue
            except (APIConnectionError, APITimeoutError, InternalServerError):
                self.budget.settle(ev, None)
                if attempt == self.retries:
                    raise
                time.sleep(min(2 ** attempt, 20))
                continue
            usage = getattr(r, "usage", None)
            self.budget.settle(ev, getattr(usage, "total_tokens", None))
            return r
        raise RuntimeError("unreachable")

    def complete(self, system: str, prompt: str, max_tokens: int = 4000) -> str:
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        try:
            r = self._call(msgs, max_tokens, json_mode=True)
        except Exception as e:  # some models reject json mode; retry plain
            if "response_format" not in str(e) and "json" not in str(e).lower():
                raise
            r = self._call(msgs, max_tokens, json_mode=False)
        return r.choices[0].message.content or ""


BACKENDS = ("claude", "groq", "openai", "replay")


def default_backend() -> str:
    """Pick a live backend from the environment (used by the web service)."""
    explicit = os.environ.get("CATQGEN_BACKEND")
    if explicit:
        return explicit
    if os.environ.get("GROQ_API_KEY"):
        return "groq"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "claude"
    return "template"


def make_client(backend: str, role: str = "gen") -> CachedClient:
    """`role` is "gen" or "judge"; on Groq gpt-oss the judge runs at low reasoning effort to save tokens."""
    if backend == "claude":
        return CachedClient(AnthropicClient())
    if backend == "groq":
        effort = os.environ.get("CATQGEN_GROQ_JUDGE_EFFORT", "low") if role == "judge" else \
            os.environ.get("CATQGEN_GROQ_EFFORT") or None
        return CachedClient(GroqClient(reasoning_effort=effort))
    if backend == "openai":
        return CachedClient(OpenAIClient())
    if backend == "replay":
        return CachedClient(None)
    raise ValueError(f"unknown backend {backend}")


def extract_json(text: str):
    """Parse the first JSON object/array in a model response (tolerates ```json fences)."""
    t = text.strip()
    if "```" in t:
        parts = t.split("```")
        for p in parts:
            p = p.strip()
            if p.startswith("json"):
                p = p[4:]
            if p.strip().startswith(("{", "[")):
                t = p
                break
    start = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("no JSON found in model output")
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(t[start:])
    return obj
