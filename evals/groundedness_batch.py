
import json
import os
from pathlib import Path
from statistics import mean

import httpx

from evals.evaluate import (
    load_questions,
    get_document_mapping,
)
from evals.groundedness import (
    BASE_URL,
    MODEL,
    retrieve_evidence,
    generate_answer,
)
from evals.groundedness_judge import (
    JUDGE_MODEL,
    judge_answer,
    calculate_groundedness,
)


OUTPUT_DIR = Path(__file__).parent / "results" / "groundedness_cases"


def select_questions():
    questions = load_questions()
    by_id = {case["id"]: case for case in questions}

    # Include the two questions we investigated earlier.
    selected = [
        by_id["REL-Q026"],
        by_id["REL-Q030"],
    ]

    selected_sources = {
        case["expected_source"] for case in selected
    }

    # Add one question from each remaining document.
    for case in questions:
        source = case["expected_source"]

        if source not in selected_sources:
            selected.append(case)
            selected_sources.add(source)

    if len(selected) != 10:
        raise ValueError("Expected exactly 10 evaluation questions")

    return selected


def case_path(case):
    return OUTPUT_DIR / f"{case['id']}.json"


def main():
    token = os.getenv("RELAY_EVAL_TOKEN")

    if not token:
        raise SystemExit("Set RELAY_EVAL_TOKEN first")

    if not MODEL:
        raise SystemExit("Set RELAY_ANSWER_MODEL first")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    cases = select_questions()

    # Phase 1: Generate answers and save evidence.
    with httpx.Client(
        base_url=BASE_URL,
        headers={"Authorization": f"Bearer {token}"},
        timeout=120,
    ) as client:

        document_mapping = get_document_mapping(client)

        for case in cases:
            path = case_path(case)

            if path.exists():
                print(f"Generation already saved: {case['id']}")
                continue

            print(f"Generating answer: {case['id']}", flush=True)

            evidence = retrieve_evidence(
                client=client,
                question=case["question"],
                document_mapping=document_mapping,
                limit=20,
            )

            answer = generate_answer(
                case["question"],
                evidence,
            )

            record = {
                "id": case["id"],
                "question": case["question"],
                "expected_source": case["expected_source"],
                "answer_model": MODEL,
                "evidence": evidence,
                "answer": answer,
            }

            path.write_text(
                json.dumps(record, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

            print(f"Saved: {case['id']}")

    # Phase 2: Judge the saved answers.
    for case in cases:
        path = case_path(case)

        record = json.loads(
            path.read_text(encoding="utf-8")
        )

        if (
            "judgment" in record
            and record.get("judge_model") == JUDGE_MODEL
        ):
            print(f"Judgment already saved: {case['id']}")
            continue

        print(f"Judging: {case['id']}", flush=True)

        judgment = judge_answer(record)

        record["judge_model"] = JUDGE_MODEL
        record["judgment"] = judgment
        record["groundedness_score"] = calculate_groundedness(
            judgment
        )

        path.write_text(
            json.dumps(record, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        print(
            f"{case['id']} groundedness: "
            f"{record['groundedness_score']}"
        )

    # Phase 3: Summarize the judgments.
    records = [
        json.loads(case_path(case).read_text(encoding="utf-8"))
        for case in cases
    ]

    scores = [
        record["groundedness_score"]
        for record in records
        if record["groundedness_score"] is not None
    ]

    print("\n=== Groundedness Summary ===")
    print(f"Cases judged: {len(records)}")
    print(f"Cases with factual claims: {len(scores)}")

    if scores:
        print(f"Average groundedness: {mean(scores):.3f}")

    print(f"Results saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
