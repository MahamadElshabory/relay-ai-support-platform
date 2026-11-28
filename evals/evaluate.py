
import json
import math
import os
import time
from pathlib import Path
from statistics import mean

import httpx

from evals.metrics import recall_at_k, reciprocal_rank


BASE_URL = os.getenv("RELAY_URL", "http://127.0.0.1:8000")
GOLDEN_FILE = Path(__file__).parent / "golden.jsonl"

MODES = ["dense", "hybrid", "hybrid_rerank"]


# 1. Load our 45 golden questions
def load_questions():
    with open(GOLDEN_FILE, encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


# 2. Map uploaded document IDs to filenames
def get_document_mapping(client):
    response = client.get("/documents")
    response.raise_for_status()

    documents = response.json()
    mapping = {}

    for document in documents:
        if document["status"] != "ready":
            continue

        filename = document["filename"]

        if filename in mapping.values():
            raise ValueError(
                f"Duplicate document filename: {filename}"
            )

        mapping[str(document["id"])] = filename

    return mapping


# 3. Search and convert chunks to document filenames
def search_sources(client, question, mode, document_mapping , timeout_seconds=120):
    response = client.post(
        "/knowledge/search",
        params={"mode": mode},
        json={
            "query": question,
            "limit": 20,
        },
        timeout=timeout_seconds,
    )

    response.raise_for_status()
    hits = response.json()["results"]

    ranked_sources = []

    for hit in hits:
        document_id = str(hit["document_id"])

        if document_id not in document_mapping:
            raise ValueError(
                f"Unknown document ID: {document_id}"
            )

        ranked_sources.append(
            document_mapping[document_id]
        )

    # Remove duplicates while preserving the ranking
    return list(dict.fromkeys(ranked_sources))


# 4. Calculate latency percentiles
def percentile(values, percent):
    if not values:
        raise ValueError("Cannot calculate percentile of empty values")

    if not 0 < percent <= 100:
        raise ValueError("Percent must be between 0 and 100")

    sorted_values = sorted(values)

    index = math.ceil(
        len(sorted_values) * percent / 100
    ) - 1

    return sorted_values[index]


# 5. Evaluate one retrieval mode against 45 questions
def evaluate_mode(client, questions, document_mapping, mode):
    print(f"\nEvaluating: {mode}")

    # Warm up the retrieval pipeline
    search_sources(
        client,
        questions[0]["question"],
        mode,
        document_mapping,
        timeout_seconds=300,
    )

    results = []
    latencies = []

    for index, case in enumerate(questions, start=1):
        start = time.perf_counter()

        sources = search_sources(
            client,
            case["question"],
            mode,
            document_mapping,
        )

        latency_ms = (time.perf_counter() - start) * 1000
        latencies.append(latency_ms)

        expected = case["expected_source"]

        result = {
            "id": case["id"],
            "expected_source": expected,
            "retrieved_sources": sources[:5],
            "recall_at_1": recall_at_k(sources, expected, 1),
            "recall_at_3": recall_at_k(sources, expected, 3),
            "recall_at_5": recall_at_k(sources, expected, 5),
            "reciprocal_rank": reciprocal_rank(sources, expected, 5),
            "latency_ms": round(latency_ms, 2),
        }

        results.append(result)
        print(f"  {index}/{len(questions)} - {case['id']}")

    summary = {
        "recall_at_1": mean(r["recall_at_1"] for r in results),
        "recall_at_3": mean(r["recall_at_3"] for r in results),
        "recall_at_5": mean(r["recall_at_5"] for r in results),
        "mrr_at_5": mean(r["reciprocal_rank"] for r in results),
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
    }

    return {
        "summary": summary,
        "questions": results,
    }


# 6. Run all three evaluation modes

def main():
    token = os.getenv("RELAY_EVAL_TOKEN")

    if not token:
        raise SystemExit("Set RELAY_EVAL_TOKEN first")

    questions = load_questions()

    # Create the results directory before starting evaluation
    output_dir = Path(__file__).parent / "results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "rel305_report.json"
    checkpoint_file = output_dir / "rel305_report_partial.json"

    report = {}

    with httpx.Client(
        base_url=BASE_URL,
        headers={"Authorization": f"Bearer {token}"},
        timeout=120,
    ) as client:

        document_mapping = get_document_mapping(client)

        expected_files = {
            question["expected_source"]
            for question in questions
        }

        missing_files = expected_files - set(document_mapping.values())

        if missing_files:
            raise ValueError(
                f"Missing evaluation documents: {missing_files}"
            )

        print(f"Loaded {len(questions)} golden questions")
        print(f"Found {len(document_mapping)} ready documents")

        # Evaluate each retrieval mode
        for mode in MODES:
            report[mode] = evaluate_mode(
                client,
                questions,
                document_mapping,
                mode,
            )

            # Save results after each completed mode
            checkpoint_file.write_text(
                json.dumps(report, indent=2),
                encoding="utf-8",
            )

            print(f"Saved results for {mode}", flush=True)

    # Save complete evaluation report
    output_file.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n=== REL-305 Evaluation Results ===")

    for mode, data in report.items():
        summary = data["summary"]

        print(f"\n{mode}")
        print(f"  Recall@1: {summary['recall_at_1']:.3f}")
        print(f"  Recall@3: {summary['recall_at_3']:.3f}")
        print(f"  Recall@5: {summary['recall_at_5']:.3f}")
        print(f"  MRR@5:    {summary['mrr_at_5']:.3f}")
        print(f"  p50:      {summary['p50_ms']:.2f} ms")
        print(f"  p95:      {summary['p95_ms']:.2f} ms")

    print(f"\nReport saved to: {output_file}")


if __name__ == "__main__":
    main()
