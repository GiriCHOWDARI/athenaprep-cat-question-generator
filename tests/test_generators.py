from fractions import Fraction

import pytest

from catqgen.generators import dilr, quant, varc
from catqgen.schema import DIFFICULTIES


@pytest.mark.parametrize("name", list(quant.TEMPLATES))
@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_quant_shortcut_matches_independent_solver(name, difficulty):
    for seed in range(6):
        q = quant.generate(name, difficulty, seed, "t")
        v = quant.verify_value(name, q.verification["params"], difficulty)
        assert v == Fraction(q.verification["answer_value"]), (name, difficulty, seed)
        if q.question_type == "MCQ":
            assert len(set(q.options.values())) == 4
            assert q.answer in q.options


@pytest.mark.parametrize("difficulty", DIFFICULTIES)
def test_dilr_arrangements_have_unique_solution(difficulty):
    for seed in range(3):
        for q in dilr.generate_arrangement_set(1, difficulty, seed):
            v = q.verification
            sols = dilr.solve(v["people"], v["clues"], v.get("colours"))
            assert len(sols) == 1
            seat, col = sols[0]
            assert q.options[q.answer] == dilr.answer_from_solution(v["question"], seat, col)


def test_dilr_clues_are_minimal():
    q = dilr.generate_arrangement_set(1, "medium", 0)[0]
    v = q.verification
    for i in range(len(v["clues"])):
        fewer = v["clues"][:i] + v["clues"][i + 1:]
        assert len(dilr.solve(v["people"], fewer, v.get("colours"), limit=2)) > 1


def test_parajumble_key_restores_source_order():
    q = varc.generate_parajumble("t", "medium", 3, "P02")
    shown = q.verification["displayed"]
    restored = [shown[int(c) - 1] for c in q.answer]
    src = next(p for p in varc.load_passages() if p["id"] == "P02")["sentences"][:5]
    assert restored == src


def test_odd_one_out_key_points_at_intruder():
    q = varc.generate_odd_one_out("t", "easy", 1, "P07")
    src = next(p for p in varc.load_passages() if p["id"] == "P07")["sentences"]
    assert q.verification["sentences"][int(q.answer) - 1] not in src
