<div align="center">

# 🎯 CAT Question Generator & Validator

**Generates CAT-style questions, then checks every one independently before it can be published.**

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-75%20passing-2ea44f)
![Sections](https://img.shields.io/badge/sections-QA%20%C2%B7%20DILR%20%C2%B7%20VARC-6f42c1)
![LLM](https://img.shields.io/badge/LLM-Groq%20%C2%B7%20Claude%20%C2%B7%20OpenAI-f55036)
![Deployed](https://img.shields.io/badge/deployed-Zoho%20Catalyst%20AppSail-e42527)

### 🌐 [Live demo: athenaprep.development.catalystappsail.in](https://athenaprep.development.catalystappsail.in)

📄 [Full documentation (PDF)](docs/AthenaPrep_CAT_QGen_Documentation.pdf) · 📊 [Evaluation report](outputs/evaluation_report.md) · 📝 [Sample questions](outputs/sample_questions.md) · ☁️ [Deployment guide](deploy/catalyst/README.md)

*Submission for the AthenaPrep **AI Engineer: Retrieval & Evaluation** assignment.*

</div>

---

## Contents

1. [What it does](#-what-it-does)
2. [Results at a glance](#-results-at-a-glance)
3. [Try the live demo](#-try-the-live-demo)
4. [What the terms on screen mean](#-what-the-terms-on-screen-mean)
5. [How it works](#%EF%B8%8F-how-it-works)
6. [Setup and usage](#-setup-and-usage)
7. [Web service and Catalyst deployment](#%EF%B8%8F-web-service-and-catalyst-deployment)
8. [Structured output](#-structured-output)
9. [Repository layout](#-repository-layout)
10. [Assumptions and limitations](#%EF%B8%8F-assumptions-and-limitations)

---

## ✨ What it does

| | |
|---|---|
| 🧮 **Generates** | CAT-style questions for **Quantitative Aptitude, DILR and VARC** at **easy / medium / hard**, each with options (or a type-in answer), the key, a step-by-step explanation and metadata. |
| 🔍 **Validates** | Every question goes through an independent validator that catches **wrong answer keys, ambiguous questions and duplicates**. Where no exact check is possible, it uses **retrieval against a verified knowledge base**. |
| 🚦 **Decides** | Each item gets one of three verdicts: **accept**, **review** (sent to a human, with reasons) or **reject**. |
| 📈 **Measures itself** | The evaluation injects 13 kinds of realistic faults into clean items and measures how many the validator catches. |

> **Core principle: generate, then verify independently.** A question is never trusted because the generator says it's right. Each item carries a machine-checkable *verification record*, and the validator re-derives the answer by a different route.

---

## 📊 Results at a glance

Measured on the 39-question sample dataset with `python -m catqgen evaluate` (fixed seeds, fully reproducible):

| Metric | Result |
|---|---|
| ✅ Answer keys confirmed by an independent route | **39 / 39** |
| 🧪 Injected faults detected (13 failure modes, 230 corrupted items) | **99.6%** |
| 🟡 Clean items flagged for review / rejected | 15% / 0% |
| 🔎 Concept retrieval Recall@1 / Recall@3 | 97% / 100% |
| 👯 Duplicate detection (labelled pairs, review threshold) | 80% recall at 100% precision; 100% end-to-end with clone and numeric-signature checks |
| 📐 Difficulty classifier: seen / unseen item types | 80% / 46% (chance 33%). This is the weakest part, and the docs analyse it. |
| 👩‍🏫 Expert reading of all 39 items | keys 100% correct, 100% unambiguous, explanations 4.2 / 5 |

Reports: [evaluation_report.md](outputs/evaluation_report.md) · [sample_questions.md](outputs/sample_questions.md) · [generated_questions.json](outputs/generated_questions.json) · [review_queue.csv](outputs/review_queue.csv)

---

## 🌐 Try the live demo

**👉 https://athenaprep.development.catalystappsail.in**

The demo runs on **Zoho Catalyst AppSail**, and the LLM backend is **Groq (`openai/gpt-oss-120b`)**.

1. **Backend.** `template` is instant and deterministic. `groq` writes new questions with the LLM, using retrieval-augmented generation.
2. Pick a **Section**, **Topic** (or type a free-text topic for the LLM backend) and **Difficulty**, then set **How many** (1 to 5).
3. Optionally tick **"also run LLM blind-solve judge"**. The LLM then solves each question 3 times without seeing the key.
4. Click **Generate and validate**. Each question card shows its verdict, the options with the key highlighted, the explanation and every validation check.

> ⏱️ The demo uses a free Groq key, which allows 8,000 tokens per minute. A batch of 5 questions with the judge takes about 3 to 5 minutes. The app paces itself to stay within the limit, and the page shows the elapsed time while it works. Template generation is instant.

API: `GET /health` · `GET /api/options` · `POST /api/generate` · `POST /api/jobs` + `GET /api/jobs/<id>` · `POST /api/validate` (details [below](#%EF%B8%8F-web-service-and-catalyst-deployment)).

---

## 📖 What the terms on screen mean

### Verdicts

| Verdict | Meaning |
|---|---|
| 🟢 **accept** | Every check passed. The item can go to the staging pool, where 10 to 15% of items are spot-audited. |
| 🟡 **review** | At least one **warning**: something could not be verified or looks risky. The item goes to a human reviewer, together with the reasons. |
| 🔴 **reject** | At least one **error**, such as a wrong key, an unsolvable puzzle or an exact duplicate. The item is logged and never shown to students. |

Each check has a **severity**: `error` leads to reject, `warning` leads to review, and `info` is only recorded.

### Validation checks

| Check | What it verifies |
|---|---|
| `schema` | All required fields exist, and the options and answer are well-formed. |
| `answer_key` | The key is **re-derived independently** by simulation, brute force, `sympy`, the item's own `solution_code` run in a sandbox, a DILR re-solve or the source text, and must match. |
| `unique_correct_option` / `options_distinct` / `options_separated` | Exactly one option is correct, and no two options are equal or numerically too close. |
| `option_length_cue` / `no_all_none_of_above` / `distractor_plausibility` | The options give nothing away, for example the key being the only long option or an "all of the above" option. |
| `explanation_matches_key` | The explanation's final answer is the same as the key. |
| `explanation_arithmetic` | Every `expr = value` in the explanation is recomputed exactly. A slip such as `7/15 = 8/15` is flagged. |
| `explanation_steps` | The explanation is a real step-by-step solution. |
| `concept_grounding` | Retrieval confirms that the explanation applies a method from the verified concept notes. |
| `duplicate` | The item is not a copy or close paraphrase of a known question. It's checked by fingerprint, hybrid cosine similarity, a number-masked clone check and a numeric signature. |
| `difficulty_label` | A classifier predicts the difficulty. If the prediction differs from the target by two levels, the item goes to review. |
| `dilr_solvable` / `dilr_unique_solution` / `dilr_determined` | The puzzle has a solution, exactly one arrangement fits the clues, and the answer doesn't depend on which arrangement you choose. |
| `di_tie` / `di_borderline` | In data-interpretation sets, there are no ties or edge cases on a threshold. |
| `pj_opener` / `pj_coherence_rank` / `oo_topic_attribution` | Para-jumble and odd-one-out sanity checks, based on the source order and retrieval. |
| `rc_evidence_verbatim` | For reading comprehension, the quoted evidence appears word for word in the passage. |
| `llm_blind_solve` | *(optional judge)* The LLM solves the question 3 times without seeing the key, and the majority answer must equal the key. |
| `llm_ambiguity` | *(optional judge)* The 3 solves disagree, or the judge flagged the question as ambiguous. |

### Other labels on a question card

| Label | Meaning |
|---|---|
| **target / predicted** | The difficulty that was asked for, and the difficulty the classifier predicts. |
| **E1 to E5 (explanation rubric)** | E1: the explanation agrees with the key. E2: it's stepwise. E3: the arithmetic is correct. E4: it's grounded in a known concept. E5: it teaches, for example by pointing out traps or why the other options are wrong. Each scores 0 or 1. |
| **generator** | `template:quant`, `template:dilr`, or `llm:<model>` for LLM-written items. |

---

## 🏗️ How it works

```mermaid
flowchart LR
  R[Request<br/>section, topic, difficulty] --> T[Template generators<br/>QA · DILR · VARC]
  R --> L[LLM generator RAG<br/>Groq / Claude / OpenAI]
  KB[(Knowledge base<br/>concepts · reference Qs · passages)] --> IDX[Retrieval index<br/>word+char TF-IDF · FAISS]
  IDX -- concepts + exemplars --> L
  T --> Q[Question JSON<br/>+ verification record]
  L --> Q
  Q --> V{Validator}
  IDX -- duplicate search / grounding --> V
  V -- accept --> P[Staging pool<br/>10-15% audit]
  V -- review --> H[Reviewer queue]
  V -- reject --> X[Log + audit]
  H -- approved items --> KB
```

**How each kind of key is re-derived:**

| Item type | Independent route |
|---|---|
| QA template | separate verifier: simulation, brute-force enumeration, or `sympy` |
| QA from the LLM | the model must return `solution_code`, which runs in an isolated subprocess |
| DILR puzzle | brute-force re-solve of the stored clue set (this also proves uniqueness) |
| DILR data set | recomputed from the stored table (this also checks ties and threshold edges) |
| Para-jumble / odd one out | provenance (source order or inserted sentence) plus topic attribution via retrieval |
| Reading comprehension | the evidence spans must appear verbatim in the passage and support the key best |

**Deployed architecture:**

```mermaid
flowchart LR
  B[Browser UI] -- POST /api/jobs --> A[Flask app on<br/>Catalyst AppSail]
  B -- poll GET /api/jobs/id --> A
  A --> W[Background job<br/>2 parallel workers]
  W -- token-per-minute budget<br/>+ 429 retry --> G[Groq API<br/>gpt-oss-120b]
  W --> V[Validator + retrieval index<br/>loaded once at start-up]
```

Catalyst's gateway ends any HTTP request that runs past about 40 to 60 s. To avoid that, the UI starts a **background job** and polls it, so long LLM batches never time out.

---

## 🚀 Setup and usage

Python 3.10 or later.

```bash
git clone https://github.com/GiriCHOWDARI/athenaprep-cat-question-generator
cd athenaprep-cat-question-generator
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

No API key is needed for the template generators, the validator, the tests or the evaluation.

| LLM backend | Credentials | Model (env override) |
|---|---|---|
| `groq` | set `GROQ_API_KEY` | `openai/gpt-oss-120b` (`CATQGEN_GROQ_MODEL`) |
| `claude` | `ant auth login`, or set `ANTHROPIC_API_KEY` | `claude-opus-5-5` (`CATQGEN_MODEL`) |
| `openai` | set `OPENAI_API_KEY` | `gpt-4o` (`CATQGEN_OPENAI_MODEL`) |

Keys are read only from the environment. Never commit them.

```bash
python -m catqgen demo                 # 30-second demonstration: generate, corrupt, catch
python -m pytest -q                    # 75 tests
python -m catqgen evaluate             # rebuild the dataset + all reports in outputs/

# templates (no key needed)
python -m catqgen generate --section QA --topic committee --difficulty hard -n 2 -v
python -m catqgen generate --section DILR --topic di --difficulty medium -v
python -m catqgen generate --section VARC --topic odd --difficulty hard -v

# LLM, retrieval-augmented, with the blind-solve judge
python -m catqgen generate --backend groq --section QA --topic "Profit & Loss" --difficulty medium -n 3 --judge groq
python -m catqgen generate --backend claude --section VARC --topic "Reading Comprehension" \
    --passage-file examples/passage.txt --difficulty medium --judge claude

# validate any JSON file of questions
python -m catqgen validate outputs/generated_questions.json

# web UI + JSON API locally (same as the Catalyst deployment)
python app.py                          # http://localhost:9000
```

QA template names: `time_work, profit_discount, interest, trains, speed_average, replacement, divisors, remainder, quadratic, right_triangle, arrangements, committee, dice, ap_sum, averages`.

<details>
<summary><b>Demo output</b> (<code>python -m catqgen demo</code>)</summary>

```
== 1. Generate and validate one item per section ==
[ACCEPT] DEMO-QA  QA/Time, Speed & Distance  target=hard predicted=hard
[ACCEPT] DILR-77a  DILR/Scheduling & Matching  target=hard predicted=hard
[ACCEPT] DEMO-VARC  VARC/Para-jumble  target=medium predicted=hard

== 2. Inject faults and re-validate ==
[REJECT] DEMO-QA~wrong_key  QA/Time, Speed & Distance  target=hard predicted=hard
           - ERROR answer_key: key is B ('640 m') but the solution 400 is option A
           - ERROR explanation_matches_key: explanation concludes '400 m (option A)' but key is B ('640 m')
[REJECT] DEMO-DILR~clue_removed  DILR/Scheduling & Matching  target=hard predicted=hard
           - WARNING dilr_unique_solution: 6 arrangements satisfy the clues
           - ERROR dilr_determined: the question's answer differs across valid arrangements: ['Blue', 'Red', 'White']
[REVIEW] DEMO-DUP  QA/Time & Work  target=easy predicted=easy
           - WARNING answer_key: no verification payload: route to human review
           - WARNING duplicate: numeric_signature_match of REF-QA-01 (similarity 1.00)
```
Full transcript: [docs/demo_transcript.txt](docs/demo_transcript.txt)
</details>

---

## ☁️ Web service and Catalyst deployment

`app.py` is a small Flask service with a browser UI and a JSON API:

| Endpoint | Purpose |
|---|---|
| `GET /` | Browser UI |
| `POST /api/jobs` | Starts a generation job in the background and returns `{"job_id"}` at once. The UI uses this. |
| `GET /api/jobs/<id>` | Returns `{"status": "running" \| "done" \| "error", "result", "elapsed_s"}` |
| `POST /api/generate` | Same body, answered in one response: `{"section","topic","difficulty","n","seed","backend","passage","judge"}` |
| `POST /api/validate` | `{"questions": [...]}` with any items in the project schema |
| `GET /api/options`, `GET /health` | Configuration and liveness |

It runs on **Zoho Catalyst AppSail** (Python 3.12 managed runtime). `bash scripts/build_appsail.sh` builds `build/appsail/` (code, data and Linux wheels), and you zip that folder and upload it in the console. [deploy/catalyst/README.md](deploy/catalyst/README.md) has the steps.

| AppSail environment variable | Value |
|---|---|
| `GROQ_API_KEY` | your Groq key, set **only** in the Catalyst console |
| `CATQGEN_GROQ_MODEL` | `openai/gpt-oss-120b` |
| `CATQGEN_BACKEND` | `groq` |
| `CATQGEN_GROQ_TPM` *(optional)* | your Groq tokens-per-minute limit (default `8000`, the free tier) |

**Rate limits.** Groq calls share a tokens-per-minute budget. On a `429` the app waits as long as Groq asks and then retries. The blind-solve judge runs at low reasoning effort to save tokens.

---

## 🧾 Structured output

```json
{
  "id": "QA-15", "section": "QA", "topic": "Permutations & Combinations", "subtopic": "restricted committee",
  "difficulty": "hard", "question_type": "MCQ",
  "stem": "A committee of 4 is to be formed from 6 men and 5 women so that it has at least two women. ...",
  "options": {"A": "189", "B": "179", "C": "26", "D": "215"}, "answer": "A",
  "explanation": "Step 1: ...\nStep 3: Valid committees = 215 - 26 = 189.\nWhy not the others: ...\nAnswer: 189 (option A)",
  "concepts": ["QA-PC-02"], "context": null, "generator": "template:quant",
  "verification": {"kind": "quant_template", "template": "committee", "params": {"m": 6, "w": 5, "r": 4, "rule": "hard"}, "answer_value": "189"},
  "metadata": {"distractor_rationale": {"D": "ignored the restriction", "...": "..."}}
}
```

---

## 📁 Repository layout

```
catqgen/
  schema.py              Question / CheckResult / ValidationReport
  generators/            quant.py (15 templates + verifiers), dilr.py, varc.py, llm_generator.py
  retrieval/             hybrid TF-IDF + FAISS index, knowledge base
  validation/            checks, sandbox, coherence, duplicates, difficulty, llm_judge, pipeline
  evaluation/            fault injection, metrics, reports
  llm.py                 Groq / Claude / OpenAI clients, token budget, JSONL response cache (replayable)
  service.py             generate/validate operations and background jobs for the web service
  dataset.py, cli.py
app.py                   Flask web UI + JSON API (Catalyst AppSail entry point)
deploy/catalyst/         app-config.json and deployment guide
data/
  knowledge_base/        concepts.jsonl (30 notes), reference_questions.jsonl (27 verified items)
  passages.jsonl         source paragraphs for VARC items
  llm_samples/           RC passages + 6 LLM-written items (see provenance note below)
  eval/                  hand paraphrases for duplicate evaluation, expert review sheet
outputs/                 generated dataset, validation report, evaluation report, reviewer queue
docs/                    PDF documentation, its Markdown source, demo transcript
examples/                sample generation requests, sample LLM responses, sample passage
scripts/                 build_reference_bank.py, build_pdf.py, build_appsail.sh
tests/                   75 tests (generators, validator, sandbox, LLM path with fake clients, Groq adapter, rate limiting, web API and jobs, retrieval)
```

---

## ⚠️ Assumptions and limitations

- **Content.** The concept notes, reference questions and passages are original and were written for this project, because public CAT papers are copyrighted. They follow the CAT format: MCQ and TITA, three sections, Indian conventions.
- **LLM samples.** 33 of the 39 sample items come from the template generators. The other 6 (4 RC, 2 QA) were written by Claude Opus 5.5 in an interactive session that followed the same RAG prompt. The live demo generates new items with Groq.
- **Difficulty** is the weakest signal. The classifier reaches 80% on item types it was trained on but 46% on unseen ones, so a mismatch only sends an item to review. The real fix is IRT calibration from student responses (docs, section 9).
- **Verbal ambiguity** (para-jumbles, near-miss odd-one-out) can't be judged reliably offline. Use the LLM judge for VARC in production.
- **Expert review** in the report was done by the author with AI assistance. It's a sanity check, not an independent faculty audit.
- **Open-weight models** follow the JSON schema less reliably than Claude, so expect a few more review verdicts. The validator catches them either way.
- **Dependencies:** numpy, scikit-learn, faiss-cpu (optional; NumPy fallback), sympy, reportlab, pytest. Optional: anthropic, openai (Groq/OpenAI), flask (web service), sentence-transformers.
