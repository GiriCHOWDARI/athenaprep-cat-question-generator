from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
KB_DIR = DATA / "knowledge_base"
CONCEPTS = KB_DIR / "concepts.jsonl"
REFERENCE_QUESTIONS = KB_DIR / "reference_questions.jsonl"
PASSAGES = DATA / "passages.jsonl"
OUTPUTS = ROOT / "outputs"
