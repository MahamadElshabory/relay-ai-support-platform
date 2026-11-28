
import json
from pathlib import Path


REPORT_PATH = Path("evals/results/rel305_report.json")
GOLDEN_PATH = Path("evals/golden.jsonl")


def main():
    report = json.loads(
        REPORT_PATH.read_text(encoding="utf-8")
    )

    questions = {
        row["id"]: row["question"]
        for line in GOLDEN_PATH.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
        for row in [json.loads(line)]
    }

    dense = report["dense"]["questions"]

    hybrid = {
        row["id"]: row
        for row in report["hybrid"]["questions"]
    }

    reranked = {
        row["id"]: row
        for row in report["hybrid_rerank"]["questions"]
    }

    for case in dense:
        if case["recall_at_1"] == 1:
            continue

        question_id = case["id"]

        print(f"\nQuestion: {question_id}")
        print(f"Text: {questions[question_id]}")
        print(f"Expected: {case['expected_source']}")

        print(
            "Dense:",
            case["retrieved_sources"][:3]
        )

        print(
            "Hybrid:",
            hybrid[question_id]["retrieved_sources"][:3]
        )

        print(
            "Reranked:",
            reranked[question_id]["retrieved_sources"][:3]
        )


if __name__ == "__main__":
    main()
