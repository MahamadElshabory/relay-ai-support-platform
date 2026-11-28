
import csv
from pathlib import Path

FILE = Path("evals/results/groundedness_manual_review.csv")


def main():
    with FILE.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError("Review CSV is empty")

    reviewed = [
        row for row in rows
        if row["human_verdict"].strip().lower()
        in {"agree", "disagree", "uncertain"}
    ]

    if len(reviewed) != len(rows):
        raise ValueError("Some claims have not been reviewed")

    agreed = sum(
        row["human_verdict"].strip().lower() == "agree"
        for row in reviewed
    )

    disagreed = sum(
        row["human_verdict"].strip().lower() == "disagree"
        for row in reviewed
    )

    uncertain = len(reviewed) - agreed - disagreed

    agreement = agreed / len(reviewed)

    print("=== Manual Review Summary ===")
    print(f"Questions reviewed: {len(set(row['question_id'] for row in reviewed))}")
    print(f"Claims reviewed: {len(reviewed)}")
    print(f"Agreed: {agreed}")
    print(f"Disagreed: {disagreed}")
    print(f"Uncertain: {uncertain}")
    print(f"Judge agreement: {agreement:.1%}")


if __name__ == "__main__":
    main()
