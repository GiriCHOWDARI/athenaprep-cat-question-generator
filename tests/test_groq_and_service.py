"""Groq adapter and web service, tested offline (no key or network needed)."""
import json
from types import SimpleNamespace

import pytest

from catqgen import llm


class _FakeCompletions:
    def __init__(self, fail_json_mode=False):
        self.calls, self.fail_json_mode = [], fail_json_mode

    def create(self, **kw):
        self.calls.append(kw)
        if self.fail_json_mode and "response_format" in kw:
            raise RuntimeError("response_format json_object is not supported by this model")
        msg = SimpleNamespace(content=json.dumps({"answer": "A"}))
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def _groq(monkeypatch, **kw):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    c = llm.GroqClient()
    fake = _FakeCompletions(**kw)
    c.client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    return c, fake


def test_groq_uses_openai_compatible_endpoint(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    monkeypatch.delenv("CATQGEN_GROQ_MODEL", raising=False)
    c = llm.GroqClient()
    assert str(c.client.base_url).rstrip("/") == "https://api.groq.com/openai/v1"
    assert c.model == "llama-3.3-70b-versatile"


def test_groq_requests_json_mode_and_falls_back(monkeypatch):
    c, fake = _groq(monkeypatch)
    assert json.loads(c.complete("Return JSON.", "q"))["answer"] == "A"
    assert fake.calls[0]["response_format"] == {"type": "json_object"}
    c, fake = _groq(monkeypatch, fail_json_mode=True)
    assert json.loads(c.complete("Return JSON.", "q"))["answer"] == "A"
    assert len(fake.calls) == 2 and "response_format" not in fake.calls[1]


def test_groq_without_key_fails_clearly(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        llm.GroqClient()


def test_default_backend_prefers_configured_key(monkeypatch):
    for k in ("CATQGEN_BACKEND", "GROQ_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert llm.default_backend() == "template"
    monkeypatch.setenv("GROQ_API_KEY", "x")
    assert llm.default_backend() == "groq"


@pytest.fixture()
def web(monkeypatch, tmp_path):
    flask = pytest.importorskip("flask")  # noqa: F841
    monkeypatch.setenv("CATQGEN_LLM_CACHE", str(tmp_path / "cache.jsonl"))
    import app as webapp
    return webapp.app.test_client()


def test_web_generate_and_validate(web):
    assert web.get("/health").get_json()["status"] == "ok"
    r = web.post("/api/generate", json={"section": "DILR", "topic": "di", "difficulty": "easy", "n": 1})
    d = r.get_json()
    assert r.status_code == 200 and d["items"] and d["items"][0]["report"]["verdict"] in ("accept", "review")
    q = d["items"][0]["question"]
    r = web.post("/api/validate", json={"questions": [q]})
    assert r.get_json()["items"][0]["report"]["verdict"] == d["items"][0]["report"]["verdict"]


def test_web_rejects_unconfigured_backend(web, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    r = web.post("/api/generate", json={"backend": "groq"})
    assert r.status_code == 400 and "not available" in r.get_json()["error"]
