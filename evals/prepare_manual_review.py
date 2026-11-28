
import csv
import json
from pathlib import Path


RESULTS_DIR = Path("evals/results/groundedness_cases")
OUTPUT_FILE = Path("evals/results/groundedness_manual_review.csv")


def main():
    files = sorted(RESULTS_DIR.glob("REL-Q*.json"))

    if len(files) != 10:
        raise ValueError(f"Expected 10 cases, found {len(files)}")

    rows = []

    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        evidence = record["evidence"]
        claims = record["judgment"]["claims"]

        full_context = "\n\n".join(
            f"[{i}] {item['source']}: {item['content']}"
            for i, item in enumerate(evidence, start=1)
        )

        for claim in claims:
            rows.append({
                "question_id": record["id"],
                "question": record["question"],
                "generated_answer": record["answer"],
                "claim": claim["claim"],
                "judge_status": claim["status"],
                "judge_reason": claim["reason"],
                "evidence_ids": str(claim["evidence_ids"]),
                "full_evidence": full_context,
                "human_verdict": "",
                "missed_claims": "",
                "answer_relevant": "",
                "review_notes": "",
            })

    with OUTPUT_FILE.open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print(f"Prepared {len(files)} cases")
    print(f"Exported {len(rows)} claim review rows")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
