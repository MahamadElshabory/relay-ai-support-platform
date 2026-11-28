"""REL-304: validate a deterministic, source-grounded evaluation dataset."""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evals" / "golden.jsonl"
KB_DIR = ROOT / "evals" / "kb"


def test_golden_dataset_is_valid():
    records = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert 40 <= len(records) <= 50

    ids = [row["id"] for row in records]
    questions = [row["question"].strip().casefold() for row in records]
    assert len(set(ids)) == len(ids)
    assert len(set(questions)) == len(questions)

    filenames = {path.name for path in KB_DIR.glob("*.md")}
    assert filenames
    for row in records:
        assert set(row) == {"id", "question", "expected_source", "category"}
        assert row["question"].strip()
        assert row["expected_source"] in filenames
        assert (KB_DIR / row["expected_source"]).read_text(encoding="utf-8").strip()

    # Ensure the benchmark does not accidentally evaluate just one policy topic.
    assert len(Counter(row["category"] for row in records)) >= 5
