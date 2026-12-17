import json

from catqgen.generators.llm_generator import build_prompt, generate_llm_question
from catqgen.retrieval.kb import default_kb
from catqgen.validation.pipeline import Validator


class FakeClient:
    """Stands in for Claude: returns a fixed JSON answer, so the LLM path is tested offline."""
    model = "fake"

    def __init__(self, payload):
        self.payload = payload
        self.prompts = []

    def complete(self, system, prompt, max_tokens=4000):
        self.prompts.append(prompt)
        return "```json\n" + json.dumps(self.payload) + "\n```"


GOOD = {
    "topic": "Time & Work", "subtopic": "combined work", "difficulty": "easy", "question_type": "MCQ",
    "stem": "P paints a wall in 6 hours and Q in 3 hours. How long do they take together?",
    "options": {"A": "2 hours", "B": "4.5 hours", "C": "9 hours", "D": "3 hours"}, "answer": "A",
    "explanation": "Step 1: Rates 1/6 + 1/3 = 1/2 per hour.\nStep 2: Time = 1 / (1/2) = 2 hours.\nAnswer: 2 hours (option A)",
    "solution_code": "def solve():\n    return 1 / (1/6 + 1/3)\n",
}


def test_prompt_is_grounded_in_retrieved_concepts():
    prompt, meta = build_prompt(default_kb(), "QA", "Time & Work", "medium")
    assert meta["retrieved_concepts"][0].startswith("QA-TW")
    assert "QA-TW" in prompt and "solution_code" in prompt


def test_llm_item_with_correct_code_passes_key_check():
    q = generate_llm_question(FakeClient(GOOD), default_kb(), "L1", "QA", "Time & Work", "easy")
    r = Validator().validate(q, register=False)
    assert all(c.passed for c in r.checks if c.name == "answer_key")


def test_llm_item_with_wrong_key_is_rejected():
    bad = dict(GOOD, answer="D", explanation=GOOD["explanation"].replace("(option A)", "(option D)").replace("Answer: 2 hours", "Answer: 3 hours"))
    q = generate_llm_question(FakeClient(bad), default_kb(), "L2", "QA", "Time & Work", "easy")
    assert Validator().validate(q, register=False).verdict == "reject"


def test_concept_retrieval_finds_the_method():
    kb = default_kb()
    assert kb.retrieve_concepts("two trains crossing each other in opposite directions", k=1)[0].doc_id == "QA-TSD-01"
    assert kb.retrieve_concepts("remainder when 3^50 is divided by 7", k=1)[0].doc_id == "QA-NS-02"
