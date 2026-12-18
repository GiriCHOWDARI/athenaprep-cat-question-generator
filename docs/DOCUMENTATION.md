# CAT Question Generation and Validation System

AthenaPrep screening assignment: AI Engineer, Retrieval & Evaluation. Author: Giri Chowdari. December 2026.

**Live demo:** https://athenaprep.development.catalystappsail.in (Zoho Catalyst AppSail, Groq `openai/gpt-oss-120b`). **Code:** https://github.com/GiriCHOWDARI/athenaprep-cat-question-generator

## 1. Summary

This project is a working Python prototype that generates CAT-style questions for all three sections (Quantitative Aptitude, DILR and VARC) at three difficulty levels. Each question comes with four options (or a type-in answer), the correct key, a step-by-step explanation and metadata. A validation pipeline checks every question before it can be published. It catches wrong answer keys, ambiguous questions and duplicate content, using retrieval against a verified knowledge base wherever an exact check is not possible.

The design principle is **generate, then verify independently**. A generated question is never trusted because the generator says it is right. Each item carries a machine-checkable verification record, and the validator re-derives the answer by a different route. The routes are a brute-force solver, a simulation, symbolic algebra, an executed program, the puzzle's own constraint set, or the source text.

Headline results on the 39-question sample dataset (all numbers reproducible with `python -m catqgen evaluate`):

| Metric | Result |
|---|---|
| Answer keys confirmed by an independent route | 39 / 39 (100%) |
| Injected faults detected (13 failure modes, 230 corrupted items) | 99.6% |
| Clean items flagged for review / rejected | 15% / 0% |
| Concept retrieval Recall@1 / Recall@3 | 97% / 100% |
| Duplicate pairs vs distinct pairs (review threshold) | 80% recall at 100% precision (+ numeric-signature and clone checks: 100% end-to-end) |
| Difficulty classifier: in-distribution / unseen item types | 80% / 46% (chance 33%) |
| Expert reading: keys correct, unambiguous, explanation score | 100%, 100%, 4.2 / 5 |

The weakest component is difficulty classification on unseen item types. Section 8 analyses this and section 9 recommends the fix, which is calibration from real student response data.

## 2. Problem framing and key decisions

The hard part of AI question generation is not producing fluent questions. It is knowing which generated questions are wrong. A large language model will produce a plausible question with a wrong key, two defensible answers, or a near copy of an existing item, and it will state its answer with the same confidence either way. The system therefore spends most of its complexity on verification and evaluation, which also matches the role's focus.

**Decision 1: two generation backends behind one schema.**
*Template generators* (QA, DILR, parts of VARC) build questions from parameters and know the answer by construction. They are cheap, deterministic and verifiable, and they produce the core sample dataset. The *LLM generator* (Claude via the Anthropic SDK, OpenAI optional) is retrieval-augmented. It covers what templates cannot, such as reading comprehension and novel scenarios. Both emit the same `Question` record and go through the same validator.

**Decision 2: every item carries its own proof.**
Template items store their parameters. DILR items store their clue set in machine-readable form. Para-jumbles store the source order. LLM QA items must return a `solution_code` program. RC items must quote verbatim evidence from the passage. The validator uses these records to re-derive the key independently.

**Decision 3: retrieval does three jobs.**
One hybrid index (word and character TF-IDF, FAISS inner-product search) grounds the LLM prompt in verified concept notes and same-topic exemplars. It also checks that an explanation applies a known method, and it finds duplicates and near duplicates. The embedder is pluggable: setting `CATQGEN_EMBEDDER` adds a sentence-transformers dense block.

**Decision 4: three verdicts, not a score.**
Each check has a severity. An *error* means reject (wrong key, unsolvable puzzle, exact duplicate). A *warning* means human review (cannot verify, possible ambiguity, near duplicate). *Info* is recorded only. Reviewers work from a queue that already says why each item is there.

**Decision 5: measure the validator, not just the generator.**
A validator that passes everything looks perfect on clean data. The evaluation therefore injects 13 kinds of realistic faults into clean items and measures detection per failure mode, alongside the false-alarm rate on clean items.

## 3. Architecture

[[DIAGRAM]]

| Component | Module | Responsibility |
|---|---|---|
| Schema | `catqgen/schema.py` | `Question`, `CheckResult`, `ValidationReport`; JSON in and out |
| Knowledge base | `data/knowledge_base/` | 30 verified concept notes (formulas, techniques) and 27 hand-verified reference questions |
| Retrieval | `catqgen/retrieval/` | Hybrid TF-IDF embeddings, FAISS `IndexFlatIP`, concept and exemplar retrieval |
| QA generator | `generators/quant.py` | 15 parametrised templates x 3 difficulty levels, each with an independent verifier |
| DILR generator | `generators/dilr.py` | Seating and matching puzzles built backwards from a hidden solution; data-interpretation sets |
| VARC generator | `generators/varc.py` | Para-jumbles and odd-sentence-out from a passage store; difficulty set through retrieval |
| LLM generator | `generators/llm_generator.py`, `llm.py` | RAG prompt, JSON schema, response cache and replay, Groq / Claude / OpenAI clients, token-per-minute budget |
| Validator | `validation/` | Schema, answer key, ambiguity, explanation, grounding, duplicates, difficulty, optional LLM judge |
| Evaluation | `evaluation/` | Fault injection, metrics, reports, reviewer queue |
| CLI | `catqgen/cli.py` | `generate`, `validate`, `build-dataset`, `evaluate`, `demo` |
| Web service | `app.py`, `catqgen/service.py` | Browser UI and JSON API, background jobs; deployed on Zoho Catalyst AppSail |

### 3.1 Structured output format

Every question, from any generator, is one JSON record:

```
{
  "id": "QA-15", "section": "QA", "topic": "Permutations & Combinations",
  "subtopic": "restricted committee", "difficulty": "hard", "question_type": "MCQ",
  "stem": "A committee of 4 is to be formed from 6 men and 5 women so that ...",
  "options": {"A": "189", "B": "179", "C": "26", "D": "215"},
  "answer": "A",
  "explanation": "Step 1: ...\nStep 3: Valid committees = 215 - 26 = 189.\n...\nAnswer: 189 (option A)",
  "concepts": ["QA-PC-02"], "context": null, "generator": "template:quant",
  "verification": {"kind": "quant_template", "template": "committee",
                   "params": {"m": 6, "w": 5, "r": 4, "rule": "hard"}, "answer_value": "189"},
  "metadata": {"distractor_rationale": {"D": "ignored the restriction", ...}}
}
```

`question_type` is `MCQ` or `TITA` (type in the answer, as in CAT). `context` holds the DILR data set or the VARC passage. `verification` is the proof record. Its `kind` decides which independent route the validator uses.

## 4. Generation

### 4.1 Quantitative Aptitude

There are 15 templates: time and work, profit and discount, interest, trains, average speed and boats, mixtures, divisors, remainders, quadratics, geometry, arrangements, committees, probability, progressions and averages. Each has easy, medium and hard variants. Each template has two halves that share no code:

- `gen()` picks parameters, writes the stem and computes the key with the textbook shortcut. It builds distractors from explicit error models, such as "used the arithmetic mean instead of the harmonic mean" or "forgot to convert km/h to m/s", so every wrong option is a mistake students really make.
- `verify()` recomputes the answer from the raw parameters by another route. It simulates the tank filling, enumerates every committee with `itertools`, solves the equations with `sympy`, or multiplies out the remainder.

Difficulty is controlled structurally: the number of reasoning steps, the number of concepts combined, and whether there is a twist (a restriction, a leak, a correction to a recorded value) or a trap near the answer. Option building enforces CAT conventions. Options are distinct after formatting, fractional distractors never appear beside an integer key, and remainder options stay below the divisor.

### 4.2 DILR

Puzzles are built backwards. The generator draws a hidden arrangement (and a colour assignment for hard sets), lists every clue that is true for it, adds clues in random order until a brute-force solver finds exactly one arrangement, then deletes every redundant clue. Every set is therefore uniquely solvable and minimal, which a test confirms. Difficulty comes from the number of entities, the number of dimensions, and whether direct "X sits in seat k" clues are allowed. The explanation is the solver's elimination trace, ordered so that the most informative clue comes first. Data-interpretation sets generate a revenue table. The generator refuses tables where the "highest growth" question would be near a tie, or where any growth rate sits within one percentage point of the question's threshold.

### 4.3 VARC

Para-jumbles and odd-sentence-out items are cut from a store of coherent source paragraphs, so the key is known by construction. Hard para-jumbles remove explicit connectives ("However", "As a result"), so the order has to come from meaning. For odd-one-out items, the retrieval index sets the difficulty. The intruder comes from the most distant passage (easy), a nearer one (medium), or is a hand-written same-topic near-miss (hard). Reading comprehension uses the LLM generator, because templates cannot write good inference questions.

### 4.4 LLM generator (retrieval-augmented)

For a request (section, topic, difficulty) the generator:

1. retrieves the top three concept notes for the topic (section-filtered) and places them in the prompt as notes the question must apply correctly;
2. retrieves one or two verified reference questions of the same topic as format and level exemplars, with an instruction not to reuse them;
3. passes the stems already generated in the batch as "do not repeat" context;
4. asks for one JSON object in the project schema plus `solution_code` (QA) or verbatim `evidence` spans (RC) and a rationale for each distractor;
5. parses it into a `Question` and sends it to the validator.

The default model is Claude Opus 5.5 (`claude-opus-5-5`), called through the official `anthropic` SDK with streaming, explicit effort and server-side refusal fallback. Groq (`--backend groq`, default `openai/gpt-oss-120b`) is supported through its OpenAI-compatible endpoint with JSON mode, as a fast, low-cost alternative for bulk drafts; the same validator decides what is accepted, so the choice of generator does not change the quality bar. Every response is cached in `outputs/llm_cache.jsonl`, keyed by a hash of the model and prompt, so runs are reproducible and tests can replay real outputs offline.

## 5. Validation and retrieval architecture

| Check | Catches | Method | Severity on failure |
|---|---|---|---|
| schema | malformed items | field and label rules | error |
| answer_key (QA template) | wrong key, shortcut bugs | independent verifier: simulation / enumeration / sympy | error |
| answer_key (QA LLM) | wrong key | execute `solution_code` in an isolated subprocess (import allow-list, timeout) | error; missing code: warning |
| dilr_solvable / unique / determined | contradictory or ambiguous puzzles | brute-force solve of the stored clue set | error / warning |
| answer_key (DI) | wrong key, near ties, borderline thresholds | recompute from the stored table | error / warning |
| answer_key (para-jumble, odd-one-out) | wrong key, tampered context | provenance: source order, inserted sentence | error |
| rc_evidence_verbatim | fabricated justification | evidence spans must occur in the passage | error |
| answer_key (RC) | wrong key | retrieval support: the key must be the option best supported by the evidence | warning |
| unique_correct_option / options_distinct | two correct answers | numeric equivalence (0.5 = 1/2), exact text | error |
| distractor plausibility, option separation, length cue, absolute language | giveaways, ambiguity | rules | warning |
| pj_opener, oo_topic_attribution | ambiguous verbal items | discourse markers; sentence-to-passage attribution through the retrieval index | error / warning |
| explanation_matches_key | explanation contradicts key | parse the final "Answer:" line | error |
| explanation_arithmetic | arithmetic slips | exact rational evaluation of every "expr = value" | warning |
| concept_grounding | wrong method or mislabelled topic | retrieve concepts for stem + explanation; tags must appear | warning |
| duplicate | copies, paraphrases, number-swapped clones | fingerprint; hybrid cosine (FAISS); number-masked cosine; numeric-signature match | error (>= 0.88) / warning |
| difficulty_label | wrong difficulty | random-forest classifier on text features | warning when off by two levels |
| llm_blind_solve / llm_ambiguity (optional) | wrong key, ambiguity in verbal items | an LLM solves the item without the key n times; majority vote and agreement | warning |

**Retrieval stack.** Documents are embedded as a weighted concatenation of a word 1-2-gram TF-IDF block and a character 3-5-gram TF-IDF block, L2-normalised, and searched with FAISS `IndexFlatIP` (exact cosine). Character n-grams keep maths notation such as `x^2` and `5/18` and morphological variants matchable. The choice was deliberate for this prototype. It is deterministic, needs no model download, and the evaluation shows it is sufficient for concept retrieval (Recall@1 97%). Its known weakness, synonym paraphrases ("factors" vs "divisors"), is covered by the numeric-signature check and by an optional dense embedder.

**Duplicate thresholds** come from a labelled set: 20 duplicate pairs (10 verbatim with whitespace changes, 10 hand-written paraphrases), 10 number-swapped clone pairs and 235 distinct same-section pairs. Every distinct pair scored below 0.70, so the review threshold sits at 0.72 (precision 100%). The reject threshold, 0.88, sits where only near-verbatim copies land.

## 6. Evaluation rubric

| Dimension | Criterion | How it is measured |
|---|---|---|
| Question accuracy | the key is correct and is the only correct option | independent verification (section 5); expert reading |
| Ambiguity | exactly one defensible answer; all data needed is present | uniqueness checks, DILR solution counting, expert reading |
| Explanation quality | E1 states the keyed answer; E2 at least two explicit steps; E3 arithmetic correct; E4 applies a known concept (retrieval); E5 pedagogy (traps, elimination, checks) | automatic rubric per item; expert 1-5 score |
| Difficulty classification | label matches the item's real difficulty | classifier vs label; leave-one-template-out; expert agreement |
| Retrieval quality | the right concept and exemplars are retrieved | Recall@1, Recall@3, MRR; exemplar same-topic precision |
| Duplicate control | copies and clones caught, distinct items left alone | labelled pairs, threshold sweep, end-to-end fault injection |
| Validator reliability | faults caught, clean items not over-flagged | fault-injection detection rate per failure mode; clean flag rate |

## 7. Test results

**Sample dataset.** 39 items: 20 QA, 9 DILR (6 sets), 10 VARC; 11 easy, 14 medium, 14 hard. Thirty-three are template-generated. Six were written by Claude Opus 5.5 in an interactive session following the same RAG prompt (4 RC, 2 QA) and are labelled as such. They were not produced by a batch API run, because no API key was available while building this prototype. Full text: `outputs/sample_questions.md`; JSON: `outputs/generated_questions.json`.

**Validation verdicts.** 33 accepted, 6 routed to review, 0 rejected. Five reviews are QA items the duplicate detector identified as isomorphic variants of reference-bank questions (same scenario, new numbers). One is an RC item whose difficulty label the classifier disputes by two levels.

**Answer accuracy.** 39 of 39 keys were confirmed by an independent route: 18 by template verifiers, 6 by the DILR constraint solver, 3 by recomputation from the table, 6 by provenance, 4 by RC evidence support and 2 by executing the model's own solution code. A manual expert reading of all 39 items agreed: every key correct and every item unambiguous.

**Explanation quality.** E1-E4 were met by 100% of items. E5 (pedagogy) was met by 75% of QA, 33% of DILR and 70% of VARC items. The expert score averaged 4.2 out of 5. The lowest scores went to DILR elimination traces (correct but mechanical) and generic para-jumble link reasons.

**Difficulty classification.** On the dataset the classifier agrees with the target label on 80% of items (QA 85%, DILR 100%, VARC 50%), with 3% off by two levels. On item types it has never seen (leave-one-template-out, 171 items) accuracy falls to 46%. On the 27 hand-written reference items (leave-one-out) it is 26%. The expert agreed with the generators' labels on 95% of items.

**Retrieval quality.** Concept retrieval over 66 labelled items: Recall@1 97%, Recall@3 100%, MRR 0.98. Removing the section filter drops Recall@1 to 91%. Exemplar retrieval returns a same-topic item first for 82% of queries. That is near the ceiling, because 15% of topics have no same-topic item in the bank.

**Fault injection.** 230 corrupted items, 99.6% detected:

| Failure mode | Injected | Detected |
|---|---|---|
| wrong key | 39 | 100% |
| wrong key with an explanation rewritten to agree | 39 | 100% |
| correct value duplicated into a second option | 30 | 100% |
| explanation contradicts key | 30 | 100% |
| arithmetic slip in a computed step | 19 | 100% |
| DILR clue removed (ambiguity) | 6 | 100% |
| DILR contradictory clue | 6 | 100% |
| fabricated RC evidence | 4 | 100% |
| LLM item without solution code | 2 | 100% |
| verbatim duplicate | 10 | 100% |
| paraphrased duplicate | 10 | 100% |
| number-swapped clone | 10 | 100% |
| mislabelled difficulty (easy and hard swapped) | 25 | 96% |

The validator flags 15% of clean items. They are the six reviews above, and none are rejected.

## 8. Error analysis

**1. Difficulty does not transfer across item types.** The classifier learns "what hard looks like" for the templates it was trained on (80%), but surface features such as length, step count and digits are weak signals for new item types (46%) and for human-written items (26%, below chance). Hand-written reference explanations are terser than template ones, so the step-count feature shifts. *Consequence:* a difficulty mismatch only sends an item to review, and only when it is two levels off.

**2. Para-jumble ambiguity cannot be judged offline.** A lexical coherence model (word overlap plus discourse markers) ranked the true order first in under 5% of jumbles during development. Ordering needs meaning. The offline validator therefore relies on provenance for the key and on a structural rule (the opening sentence must not start with a back-reference). The real ambiguity check is the LLM blind-solve judge, which needs an API key.

**3. Same-topic near-miss intruders evade topic attribution.** For hard odd-one-out items the intruder is on topic by design, so retrieval-based attribution cannot single it out. The validator reports "cannot confirm automatically" instead of guessing. The expert marked one hard item (VARC-06) as worth a second reviewer.

**4. Lexical similarity misses synonym paraphrases.** Hybrid TF-IDF scored some hand paraphrases as low as 0.60 ("number of positive factors of 360" vs "how many positive divisors does 360 have"), below the review threshold. The numeric-signature check closed this gap for QA (end-to-end paraphrase detection 100%), but VARC and DILR paraphrases would still depend on wording overlap.

**5. Duplicate policy vs expert judgement.** The validator and the expert agreed on accept/flag for 82% of items. Every disagreement was an isomorphic variant of a reference question. The validator flags it (correct by policy). The expert judged it publishable for a practice set. Whether variants are allowed is a product decision, so it belongs with the reviewer, not the code.

**6. Issues found only by human reading.** A first reading round found three generator defects that no check covered: a remainder option larger than the divisor (an impossible value that gives the answer away), a fraction-formatted percentage among one-decimal options, and a redundant "= 120/17 = 120/17" step. All three were fixed in the generator, and the first is now enforced generically (`max_value`). One formatting issue remains open as a recorded finding (QA-04 shows 20/3% where CAT would print 6.67%).

**7. Validation of the validator has a bias.** The fault types were designed by the same person who built the checks, so the detection rates are an upper bound. Faults that nobody anticipated are the ones that matter. That is the argument for the human audit sample in section 10.

## 9. Improvement recommendations

1. **Calibrate difficulty from student data.** Serve generated items in practice tests, fit a 2-parameter IRT model (difficulty and discrimination) on responses, and use the fitted values as labels. Until enough responses exist, add LLM-judge difficulty ratings and pairwise "which is harder" comparisons as features.
2. **Turn on the LLM judge for VARC and DILR.** Blind-solve each item three times with a different model from the generator, and route on disagreement. This is the main missing ambiguity signal for verbal items.
3. **Use dense embeddings for duplicates in production.** Add a multilingual sentence-transformer (or a hosted embedding model) as the third retrieval block, re-run the threshold sweep, and keep the numeric-signature and clone checks as cheap first passes. Move the index to a persistent store (FAISS on disk, or ChromaDB) once the bank passes a few thousand items.
4. **Grow the reference bank from the review loop.** Every item a reviewer approves, with its final difficulty, goes into the bank. That improves exemplar retrieval (now capped by topic coverage), duplicate coverage and difficulty training data at once.
5. **Write explanations in two passes.** Keep the verified template or solver output as the factual skeleton, then have an LLM rewrite it into a teacher-style explanation under the constraint that every number must match the skeleton. The arithmetic and answer checks already enforce that. This targets the low E5 scores in DILR.
6. **Generate larger DILR sets and more question types.** Four questions per set, with tables and charts, and "which of the following must be true" questions answered across all solutions.
7. **Harden the sandbox.** Run model-written code in a container or WASM runtime with no network, not only an isolated subprocess.

## 10. Human review mechanism

Automation decides what reviewers look at. It does not replace them.

**Routing.**

- *Reject* (any error): discarded automatically and logged with the reason. A sample of 10% is audited weekly to catch over-rejection.
- *Review* (any warning): goes to the reviewer queue (`outputs/review_queue.csv`) with the failed checks attached, so the reviewer starts from the specific doubt.
- *Accept*: published to a staging pool. Before release, 10-15% are sampled at random for a blind audit, and 100% of new item types or new templates are audited until 50 items in a row pass.

**Roles.**

- *Subject reviewer* (one per section, a CAT faculty member): solves the item without looking at the key, then compares. Scores ambiguity, explanation (1-5) and difficulty, and accepts, edits or rejects.
- *Second reviewer*: required for VARC inference and odd-one-out items, and for any item where the first reviewer's blind answer differed from the key.
- *Content lead*: owns policy questions, such as whether isomorphic variants are allowed in mocks or only in practice sets.

**Reviewer rubric.** Key correct (yes/no); single defensible answer (yes/no); all data present (yes/no); explanation 1-5 (correct, complete, teaches the method, names the trap); difficulty easy, medium or hard; CAT style and syllabus fit (yes/no); decision with a reason code.

**Feedback loop.** Every decision is stored with its reason code. Approved items join the reference bank. Reason codes are counted per template and per prompt. When a template's rejection rate rises above 5%, it is fixed or retired, as with the defects in section 8. Reviewer-assigned difficulty and later IRT estimates retrain the difficulty classifier.

**Release metrics.** Track key-error rate after publication (target: zero, and every incident is a post-mortem), learner "report a problem" rate per 1,000 attempts, and agreement between the validator verdict and the reviewer decision.

## 11. Assumptions, limitations and dependencies

**Assumptions.** Questions follow the CAT format: four-option MCQs and TITA items, QA / DILR / VARC sections, and Indian conventions (Rs., km/h). "Difficulty" means difficulty for a well-prepared CAT aspirant. The reference bank and passages are original content written for this project, because public CAT papers are copyrighted.

**Limitations.**

- The 33 template items are reliable but formulaic. Novelty depends on the LLM path, which was exercised here with six interactively written items and offline replay tests, not a large batch run.
- The knowledge base is small (30 concepts, 27 reference questions, 10 passages). Exemplar retrieval and difficulty training are limited by it.
- The difficulty classifier generalises poorly to unseen item types (section 8).
- Offline VARC ambiguity checks are weak without the LLM judge.
- The expert review in this report was done by the system's author (with AI assistance), not by an independent CAT faculty member. It is a sanity check, not an independent audit.

**Dependencies.** Python 3.10+, numpy, scikit-learn, sympy, faiss-cpu (optional; exact NumPy fallback); optional: anthropic (Claude backend and judge), openai (Groq and OpenAI backends), flask (web service), sentence-transformers (dense embeddings), reportlab (builds this PDF), pytest.

## 12. Setup and demonstration

```
git clone https://github.com/GiriCHOWDARI/athenaprep-cat-question-generator
cd athenaprep-cat-question-generator
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m catqgen demo                    # 30-second end-to-end demonstration
python -m pytest -q                       # 75 tests
python -m catqgen evaluate                # rebuilds the dataset and every report in outputs/

# template generation (no API key needed)
python -m catqgen generate --section QA --topic committee --difficulty hard -n 2 -v
python -m catqgen generate --section DILR --topic di --difficulty medium -v

# LLM generation with Claude (ant auth login, or set ANTHROPIC_API_KEY)
python -m catqgen generate --backend claude --section QA --topic "Time & Work" --difficulty hard -n 3 --out outputs/new.json
python -m catqgen generate --backend claude --section VARC --topic "Reading Comprehension" \
       --passage-file examples/passage.txt --difficulty medium --judge claude
python -m catqgen generate --backend groq --section QA --topic "Profit & Loss" -n 3   # needs GROQ_API_KEY
python -m catqgen validate outputs/new.json

python app.py                             # web UI + JSON API on port 9000 (pip install flask)
```

**Deployment on Zoho Catalyst.** The same service runs on Catalyst AppSail (Python 3.12 managed runtime): `scripts/build_appsail.sh` builds the deployable folder, `deploy/catalyst/app-config.json` sets the start command (`python3 -u app.py`, port from `X_ZOHO_CATALYST_LISTEN_PORT`) and 512 MB memory, and the Groq key is set as an AppSail environment variable in the console, never in the repository.

Demonstration output (`python -m catqgen demo`, also in `docs/demo_transcript.txt`): one hard item per section is generated and accepted. Then three faults are injected. A wrong key is rejected because the independent solver gives option A while the key says B. A DILR set with one clue removed is rejected because six arrangements now satisfy the clues and the answer differs across them. A paraphrase of a reference question is sent to review as a numeric-signature duplicate.

## 13. Live deployment and how to use it

The system is deployed as a web application on **Zoho Catalyst AppSail** at **https://athenaprep.development.catalystappsail.in**. The LLM backend is **Groq** running `openai/gpt-oss-120b`. Groq is a fast hosted inference service for open-weight models and offers an OpenAI-compatible API.

### 13.1 Using the web app

1. **Backend.** `template` builds questions from verified templates and is instant. `groq` writes new questions with the LLM, using retrieval-augmented generation: the prompt includes the closest verified concept notes and exemplar questions from the knowledge base.
2. **Section, topic and difficulty.** Pick QA, DILR or VARC, a topic (or type a free-text topic for the LLM), and easy, medium or hard.
3. **How many and seed.** Up to 5 questions per batch. The seed makes template output reproducible.
4. **Also run LLM blind-solve judge.** The LLM solves each finished question 3 times without seeing the key, and its majority answer is compared with the key.
5. **Generate and validate.** Each question appears as a card showing its verdict, the options with the key highlighted, the explanation and every validation check with its result.

### 13.2 What the terms on screen mean

| Term | Meaning |
|---|---|
| accept / review / reject | The verdict. Reject means at least one *error* check failed. Review means at least one *warning*, and the item goes to a human with the reasons. Accept means everything passed. |
| severity | Each check is an *error* (reject), a *warning* (review) or *info* (recorded only). |
| answer_key | The key re-derived by an independent route (solver, simulation, `sympy`, sandboxed `solution_code`, DILR re-solve, source text) must match the stored key. |
| unique_correct_option, options_distinct | Exactly one option is correct, and no two options are the same. |
| explanation_matches_key | The final answer stated in the explanation equals the key. |
| explanation_arithmetic | Every `expression = value` in the explanation is recomputed exactly. |
| concept_grounding | Retrieval confirms that the explanation uses a method from the verified concept notes. |
| duplicate | The item is not a copy or paraphrase of a known item (fingerprint, hybrid cosine, number-masked clone, numeric signature). |
| difficulty_label, target / predicted | A classifier predicts difficulty. A mismatch of two levels sends the item to review. |
| dilr_solvable / unique_solution / determined | The puzzle has exactly one arrangement that fits the clues, and the asked answer is fixed. |
| rc_evidence_verbatim | Quoted evidence appears word for word in the RC passage. |
| llm_blind_solve, llm_ambiguity | Optional judge: the majority of 3 blind solves must equal the key. Disagreement, or an ambiguity flag from the judge, triggers review. |
| E1-E5 rubric | Explanation quality: E1 agrees with the key, E2 is stepwise, E3 has correct arithmetic, E4 is concept-grounded, E5 teaches (traps, eliminations, why the other options are wrong). |

### 13.3 Deployed architecture

The browser posts a request to `POST /api/jobs`, which starts a **background job** inside the Flask app and returns a job id at once. The page then polls `GET /api/jobs/<id>` every 2 seconds until the result is ready. This is needed because Catalyst's gateway ends any single HTTP request that runs longer than about 40-60 seconds (HTTP 408), and a batch of 5 LLM questions with the judge can take longer.

Inside the job, question generation and judge solves run in parallel, 2 at a time. All Groq calls share a **tokens-per-minute budget**: the free Groq tier allows 8,000 tokens per minute, and one generated question uses about 2,000-3,000 tokens. Each call reserves an estimate before it is sent, waits while the last minute would exceed the limit, and then records the actual usage. If Groq still answers 429 (rate limited), the client waits as long as Groq asks and retries. The judge runs at low reasoning effort to save tokens. On the free tier a batch of 5 questions with the judge takes about 3-5 minutes. With a paid key, `CATQGEN_GROQ_TPM` raises the budget.

The validator, knowledge base, retrieval index and difficulty classifier load once at start-up (about 3 seconds) and are shared by all requests. The Groq API key is set only as an AppSail environment variable in the Catalyst console and never appears in the repository.

| Environment variable | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq credentials (console only) |
| `CATQGEN_GROQ_MODEL` | Groq model, `openai/gpt-oss-120b` |
| `CATQGEN_BACKEND` | default backend, `groq` |
| `CATQGEN_GROQ_TPM` | tokens-per-minute budget (default 8000) |
| `CATQGEN_LLM_CONCURRENCY` | parallel LLM calls per batch (default 2) |

## Appendix: sample generated questions

[[SAMPLES]]
