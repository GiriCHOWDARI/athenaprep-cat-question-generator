# CAT Question Generator and Validator

An AI-powered system that **generates CAT-style questions** (Quantitative Aptitude, DILR, VARC) at three difficulty levels, with options, keys and step-by-step explanations, and then **validates every question independently**. The validator catches wrong answer keys, ambiguous questions and duplicate content, using retrieval against a verified knowledge base wherever an exact check is not possible.

Submission for the AthenaPrep *AI Engineer: Retrieval & Evaluation* assignment.
Full write-up (architecture, rubric, results, error analysis, human review process): **[docs/AthenaPrep_CAT_QGen_Documentation.pdf](docs/AthenaPrep_CAT_QGen_Documentation.pdf)** (source: [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md)).

## Results at a glance

Measured on the 39-question sample dataset with `python -m catqgen evaluate` (fixed seeds, fully reproducible):

| Metric | Result |
|---|---|
| Answer keys confirmed by an independent route | **39 / 39** |
| Injected faults detected (13 failure modes, 230 corrupted items) | **99.6%** |
| Clean items flagged for review / rejected | 15% / 0% |
| Concept retrieval Recall@1 / Recall@3 | 97% / 100% |
| Duplicate detection (labelled pairs, review threshold) | 80% recall at 100% precision; 100% end-to-end with clone and numeric-signature checks |
| Difficulty classifier: seen / unseen item types | 80% / 46% (chance 33%): the weakest part, analysed in the docs |
| Expert reading of all 39 items | keys 100% correct, 100% unambiguous, explanations 4.2 / 5 |

Reports: [outputs/evaluation_report.md](outputs/evaluation_report.md) · questions: [outputs/sample_questions.md](outputs/sample_questions.md) · JSON: [outputs/generated_questions.json](outputs/generated_questions.json) · reviewer queue: [outputs/review_queue.csv](outputs/review_queue.csv)

## How it works

```mermaid
flowchart LR
  R[Request<br/>section, topic, difficulty] --> T[Template generators<br/>QA · DILR · VARC]
  R --> L[LLM generator RAG<br/>Claude / OpenAI]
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

**Generate, then verify independently.** Each item carries a *verification record*, and the validator re-derives the key by a different route:

| Item type | How the key is re-derived |
|---|---|
| QA template | independent verifier: simulation, brute-force enumeration, or `sympy` |
| QA from the LLM | model must return `solution_code`; executed in an isolated subprocess |
| DILR puzzle | brute-force re-solve of the stored clue set (also proves uniqueness) |
| DILR data set | recomputed from the stored table (also checks ties and threshold edges) |
| Para-jumble / odd one out | provenance (source order / inserted sentence) + topic attribution via retrieval |
| Reading comprehension | evidence spans must be verbatim in the passage and support the key best |

Other checks: one correct option only (numeric equivalence), distractor giveaways, explanation states the key, exact arithmetic in every `expr = value`, concept grounding through retrieval, duplicates (fingerprint, hybrid cosine, number-masked clone, numeric signature), difficulty classifier, and an optional LLM blind-solve judge. Verdicts: **accept**, **review** (warnings, with reasons) or **reject** (errors).

## Setup

Python 3.10 or later.

```bash
git clone https://github.com/GiriCHOWDARI/athenaprep-cat-question-generator
cd athenaprep-cat-question-generator
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

No API key is needed for the template generators, the validator, the tests or the evaluation. LLM backends:

| Backend | Credentials | Model (env override) |
|---|---|---|
| `claude` | `ant auth login`, or set `ANTHROPIC_API_KEY` | `claude-opus-5-5` (`CATQGEN_MODEL`) |
| `groq` | set `GROQ_API_KEY` (`pip install openai`) | `llama-3.3-70b-versatile` (`CATQGEN_GROQ_MODEL`, e.g. `openai/gpt-oss-120b`) |
| `openai` | set `OPENAI_API_KEY` | `gpt-4o` (`CATQGEN_OPENAI_MODEL`) |

Groq is called through its OpenAI-compatible endpoint (`https://api.groq.com/openai/v1`) with JSON mode on. Keys are read only from the environment; never commit them.

## Usage

```bash
python -m catqgen demo                 # 30-second demonstration: generate, corrupt, catch
python -m pytest -q                    # 70 tests
python -m catqgen evaluate             # rebuild the dataset + all reports in outputs/

# generate with templates (no key needed)
python -m catqgen generate --section QA --topic committee --difficulty hard -n 2 -v
python -m catqgen generate --section DILR --topic di --difficulty medium -v
python -m catqgen generate --section VARC --topic odd --difficulty hard -v

# generate with Claude (retrieval-augmented), optionally with the blind-solve judge
python -m catqgen generate --backend claude --section QA --topic "Time & Work" --difficulty hard -n 3 --out outputs/new.json
python -m catqgen generate --backend claude --section VARC --topic "Reading Comprehension" \
    --passage-file examples/passage.txt --difficulty medium --judge claude

# generate with Groq instead (export GROQ_API_KEY first)
python -m catqgen generate --backend groq --section QA --topic "Profit & Loss" --difficulty medium -n 3 --judge groq

# web UI + JSON API (same as the Catalyst deployment)
pip install flask && python app.py     # http://localhost:9000

# validate any JSON file of questions
python -m catqgen validate outputs/generated_questions.json
```

QA template names: `time_work, profit_discount, interest, trains, speed_average, replacement, divisors, remainder, quadratic, right_triangle, arrangements, committee, dice, ap_sum, averages`.

Demonstration output ([docs/demo_transcript.txt](docs/demo_transcript.txt)):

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

## Structured output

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

## Web service and Zoho Catalyst deployment

`app.py` is a small Flask service with a browser UI and a JSON API:

- `GET /` UI: pick backend, section, topic and difficulty, then see each question with its verdict and every check.
- `POST /api/generate` with `{"section","topic","difficulty","n","seed","backend","passage","judge"}`.
- `POST /api/validate` with `{"questions": [...]}` (any items in the project schema).
- `GET /api/options`, `GET /health`.

It runs on Zoho Catalyst AppSail (Python 3.12 managed runtime). `bash scripts/build_appsail.sh` builds `build/appsail/` (code, data and Linux wheels, about 245 MB), and [deploy/catalyst/README.md](deploy/catalyst/README.md) has the CLI steps. Set `GROQ_API_KEY` as an AppSail environment variable in the Catalyst console; the template backend works without it.

## Repository layout

```
catqgen/
  schema.py              Question / CheckResult / ValidationReport
  generators/            quant.py (15 templates + verifiers), dilr.py, varc.py, llm_generator.py
  retrieval/             hybrid TF-IDF + FAISS index, knowledge base
  validation/            checks, sandbox, coherence, duplicates, difficulty, llm_judge, pipeline
  evaluation/            fault injection, metrics, reports
  llm.py                 Claude / Groq / OpenAI clients with a JSONL response cache (replayable)
  service.py             generate/validate operations behind the web service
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
tests/                   70 tests (generators, validator, sandbox, LLM path with a fake client, Groq adapter, web API, retrieval)
```

## Assumptions, limitations, dependencies

- **Content.** The concept notes, reference questions and passages are original and were written for this project (public CAT papers are copyrighted). They follow the CAT format: MCQ and TITA, three sections, Indian conventions.
- **LLM samples.** 33 of the 39 sample items come from the template generators. The other 6 (4 RC, 2 QA) were written by Claude Opus 5.5 in an interactive session that followed the same RAG prompt. No API key was available while building, so the batch Claude path is tested offline with a fake client and a replay cache. With a key, the same commands produce live generations.
- **Difficulty** is the weakest signal. The classifier reaches 80% on item types it was trained on but 46% on unseen ones. A mismatch therefore only routes an item to review. The real fix is IRT calibration from student responses (see the docs, section 9).
- **Verbal ambiguity** (para-jumbles, near-miss odd-one-out) cannot be judged reliably offline. Use `--judge claude` (or `--judge groq`) for VARC in production.
- **Expert review** in the report was done by the author with AI assistance. It is a sanity check, not an independent faculty audit.
- **Groq path.** The Groq adapter is tested offline with a fake client (no Groq key or network access was available while building). Open-weight models follow the JSON schema less reliably than Claude, so expect a few more parse failures and review verdicts; the validator catches them either way.
- **Dependencies:** numpy, scikit-learn, faiss-cpu (optional; NumPy fallback), sympy, reportlab, pytest. Optional: anthropic, openai (Groq/OpenAI), flask (web service), sentence-transformers.
