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


class GroqClient(OpenAIClient):
    """Groq via its OpenAI-compatible endpoint (fast open-weight models).

    Credentials: GROQ_API_KEY (never commit it; on Catalyst set it as an
    AppSail environment variable).  Model defaults to openai/gpt-oss-120b (Groq retired
    llama-3.3-70b-versatile in Aug 2026); override with CATQGEN_GROQ_MODEL.  JSON mode is
    requested because every generator/judge prompt asks for one JSON object.
    """

    BASE_URL = "https://api.groq.com/openai/v1"

    def __init__(self, model: str | None = None, api_key: str | None = None):
        from openai import OpenAI

        key = api_key or os.environ.get("GROQ_API_KEY")
        if not key:
            raise RuntimeError("GROQ_API_KEY is not set")
        # More retries than the SDK default: free-tier Groq keys hit 429 rate limits quickly, and the SDK backs off.
        self.client = OpenAI(api_key=key, base_url=os.environ.get("GROQ_BASE_URL", self.BASE_URL),
                             max_retries=int(os.environ.get("CATQGEN_LLM_RETRIES", "4")), timeout=90.0)
        self.model = model or os.environ.get("CATQGEN_GROQ_MODEL", "openai/gpt-oss-120b")

    def complete(self, system: str, prompt: str, max_tokens: int = 4000) -> str:
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        try:
            r = self.client.chat.completions.create(
                model=self.model, max_tokens=max_tokens, temperature=0.4,
                response_format={"type": "json_object"}, messages=msgs,
            )
        except Exception as e:  # some models reject json mode; retry plain
            if "response_format" not in str(e) and "json" not in str(e).lower():
                raise
            r = self.client.chat.completions.create(
                model=self.model, max_tokens=max_tokens, temperature=0.4, messages=msgs,
            )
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


def make_client(backend: str) -> CachedClient:
    if backend == "claude":
        return CachedClient(AnthropicClient())
    if backend == "groq":
        return CachedClient(GroqClient())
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
