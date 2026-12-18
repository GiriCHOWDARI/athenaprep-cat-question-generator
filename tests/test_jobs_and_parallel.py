"""Background jobs and parallel LLM calls (the AppSail gateway ends requests after ~40-60 s)."""
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
flask = pytest.importorskip("flask")

from catqgen import service  # noqa: E402


class SlowJudge:
    """Answers every blind-solve with option A after a fixed delay."""
    model = "fake-judge"

    def __init__(self, delay=0.3):
        self.delay, self.calls = delay, 0

    def complete(self, system, prompt, max_tokens=4000):
        self.calls += 1
        time.sleep(self.delay)
        return json.dumps({"answer": "A", "confidence": 0.9, "ambiguous": False, "issues": []})


@pytest.fixture
def fake_judge(monkeypatch):
    j = SlowJudge()
    monkeypatch.setattr(service, "live_backends", lambda: ["template", "fake"])
    monkeypatch.setattr(service, "client", lambda name, role="gen": j)
    return j


def test_judge_calls_run_in_parallel(fake_judge):
    t0 = time.time()
    out = service.generate({"section": "QA", "backend": "template", "judge": "fake", "n": 5})
    took = time.time() - t0
    assert len(out["items"]) == 5 and fake_judge.calls == 15
    names = {c["name"] for it in out["items"] for c in it["report"]["checks"]}
    assert "llm_blind_solve" in names
    assert took < 15 * fake_judge.delay / 2  # sequential would be 4.5 s


def test_job_api_runs_in_background(fake_judge):
    import app as webapp
    c = webapp.app.test_client()
    r = c.post("/api/jobs", json={"section": "QA", "backend": "template", "judge": "fake", "n": 2})
    assert r.status_code == 202
    jid = r.get_json()["job_id"]
    for _ in range(100):
        s = c.get(f"/api/jobs/{jid}").get_json()
        if s["status"] != "running":
            break
        time.sleep(0.1)
    assert s["status"] == "done", s
    assert len(s["result"]["items"]) == 2
    assert c.get("/api/jobs/nope").status_code == 404
    assert c.post("/api/jobs", json={"backend": "nope"}).status_code == 400


def test_token_budget_waits_when_the_minute_is_full():
    from catqgen.llm import TokenBudget
    b = TokenBudget(tpm=1000, window=0.5)
    t0 = time.time()
    b.settle(b.acquire(800), 800)
    b.settle(b.acquire(800), 800)  # must wait for the first to leave the window
    assert time.time() - t0 >= 0.45


def test_groq_retries_after_429(monkeypatch):
    from types import SimpleNamespace

    import openai
    try:
        import httpx2 as httpx  # openai>=3 ships on httpx2
    except ImportError:
        import httpx

    from catqgen import llm
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    monkeypatch.setattr(llm, "_groq_budget", llm.TokenBudget(100000))
    c = llm.GroqClient(reasoning_effort="low")
    calls = []

    def create(**kw):
        calls.append(kw)
        if len(calls) == 1:
            resp = httpx.Response(429, request=httpx.Request("POST", "https://x"), headers={"retry-after": "0.1"})
            raise openai.RateLimitError("Rate limit reached ... Please try again in 100ms.", response=resp, body=None)
        msg = SimpleNamespace(content='{"answer": "A"}')
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=SimpleNamespace(total_tokens=500))

    c.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    assert json.loads(c.complete("s", "p"))["answer"] == "A"
    assert len(calls) == 2 and calls[1]["reasoning_effort"] == "low"


def test_retry_after_parses_groq_message():
    from catqgen.llm import _retry_after
    assert abs(_retry_after(Exception("Please try again in 8.4375s. Need more")) - 8.4375) < 1e-6
    assert abs(_retry_after(Exception("try again in 1m2.5s")) - 62.5) < 1e-6
