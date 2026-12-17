import copy

import pytest

from catqgen.generators import dilr, quant
from catqgen.validation.explanation import arithmetic_errors
from catqgen.validation.pipeline import Validator
from catqgen.validation.sandbox import run_solution


@pytest.fixture(scope="module")
def validator():
    return Validator()


def names(report):
    return {c.name for c in report.failed() if c.severity != "info"}


def test_clean_item_is_accepted(validator):
    q = quant.generate("committee", "hard", 3, "T1")
    assert validator.validate(q, register=False).verdict == "accept"


def test_wrong_key_is_rejected(validator):
    q = quant.generate("trains", "medium", 2, "T2")
    bad = copy.deepcopy(q)
    bad.answer = next(k for k in "ABCD" if k != q.answer)
    r = validator.validate(bad, register=False)
    assert r.verdict == "reject" and "answer_key" in names(r)


def test_consistent_wrong_key_still_caught(validator):
    q = quant.generate("interest", "hard", 2, "T3")
    bad = copy.deepcopy(q)
    bad.answer = next(k for k in "ABCD" if k != q.answer)
    bad.explanation = bad.explanation.rsplit("Answer:", 1)[0] + f"Answer: {bad.options[bad.answer]} (option {bad.answer})"
    r = validator.validate(bad, register=False)
    assert "answer_key" in names(r)


def test_two_correct_options_flagged(validator):
    q = quant.generate("dice", "easy", 1, "T4")
    bad = copy.deepcopy(q)
    other = next(k for k in "ABCD" if k != q.answer)
    bad.options[other] = q.options[q.answer]
    assert {"unique_correct_option", "options_distinct"} & names(validator.validate(bad, register=False))


def test_removed_clue_makes_puzzle_ambiguous(validator):
    q = dilr.generate_arrangement_set(3, "hard", 4)[0]
    bad = copy.deepcopy(q)
    bad.verification["clues"] = bad.verification["clues"][1:]
    assert {"dilr_unique_solution", "dilr_determined"} & names(validator.validate(bad, register=False))


def test_paraphrased_reference_question_is_flagged(validator):
    ref = validator.kb.reference[0]
    dup = copy.deepcopy(ref)
    dup.id = "PARA"
    dup.stem = "Working alone, A needs 12 days to complete a job while B needs 18 days. How many days will the two take together?"
    assert "duplicate" in names(validator.validate(dup, register=False))


def test_arithmetic_checker():
    assert arithmetic_errors("Time = 250/25 = 10 seconds.") == []
    assert arithmetic_errors("Time = 250/25 = 11 seconds.")
    assert arithmetic_errors("This gives 2n^2 + n - 210 = 0.") == []


def test_sandbox_runs_and_blocks():
    v, err = run_solution("def solve():\n    return 3 * 25\n")
    assert v == 75 and not err
    v, err = run_solution("import os\ndef solve():\n    return os.getpid()\n")
    assert v is None and "not allowed" in err
    v, err = run_solution("def solve():\n    while True:\n        pass\n", timeout=1)
    assert v is None and err == "timeout"


def test_reference_bank_is_internally_consistent(validator):
    for q in validator.kb.reference:
        r = validator.validate(q, register=False)
        assert "schema" not in names(r)
        assert "explanation_matches_key" not in names(r), q.id
