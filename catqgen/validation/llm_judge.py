"""Optional LLM judge: blind solving + ambiguity review (used when a live LLM is configured).

The judge never sees the key.  It solves the item `n` times; we compare the
majority answer with the key and look at agreement across samples.
  * majority != key              -> warning: possible wrong key
  * low agreement / judge flags  -> warning: possible ambiguity
This is most useful for VARC and DILR, where no symbolic solver exists.
"""
from __future__ import annotations

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from ..llm import LLMClient, extract_json
from ..schema import CheckResult, Question

SYSTEM = ("You are an expert CAT examiner reviewing a draft question. Solve it independently and carefully. "
          "Then say whether the question is ambiguous (more than one defensible answer, missing data, unclear wording). "
          "Return only JSON.")


def judge_prompt(q: Question, sample: int) -> str:
    body = {"context": q.context, "question": q.stem, "options": q.options, "type": q.question_type}
    return (f"Review #{sample}. Question:\n{json.dumps(body, ensure_ascii=False, indent=1)}\n\n"
            'Return {"answer": "<option label or TITA value>", "confidence": 0-1, "ambiguous": true|false, '
            '"issues": ["..."], "explanation_quality_1to5": null}')


def llm_judge(q: Question, client: LLMClient, n: int = 3, parallel: bool = True) -> list[CheckResult]:
    def solve(i: int) -> dict:
        return extract_json(client.complete(SYSTEM, judge_prompt(q, i + 1), max_tokens=4000))

    try:
        if parallel and n > 1:  # the samples are independent, so run them at once (web requests have a time limit)
            with ThreadPoolExecutor(max_workers=n) as ex:
                samples = list(ex.map(solve, range(n)))
        else:
            samples = [solve(i) for i in range(n)]
    except Exception as e:
        return [CheckResult("llm_judge", False, "warning", f"judge unavailable: {e}")]
    answers, flags, issues = [], 0, []
    for d in samples:
        answers.append(str(d.get("answer", "")).strip())
        flags += bool(d.get("ambiguous"))
        issues += d.get("issues", [])[:2]
    maj, cnt = Counter(answers).most_common(1)[0]
    res = [CheckResult("llm_blind_solve", maj == q.answer, "info" if maj == q.answer else "warning",
                       "" if maj == q.answer else f"judge majority answer {maj} ({cnt}/{n}) differs from key {q.answer}",
                       {"answers": answers})]
    if cnt < n or flags:
        res.append(CheckResult("llm_ambiguity", False, "warning",
                               f"agreement {cnt}/{n}, ambiguity flags {flags}/{n}: {issues[:3]}"))
    return res
