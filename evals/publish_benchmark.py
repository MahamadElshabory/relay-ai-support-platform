"""REL-306: publish the existing evaluation artifacts as a reproducible Markdown report.

Run from the Relay project root:
    python -m evals.publish_benchmark

Inputs:
    evals/golden.jsonl
    evals/results/rel305_report.json
    evals/results/groundedness_cases/REL-Q*.json
    evals/results/groundedness_manual_review.csv

Outputs:
    evals/results/rel305_manual_review_summary.json
    evals/reports/retrieval_benchmark_v0.1.md
"""

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean


EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"
REPORT_PATH = RESULTS_DIR / "rel305_report.json"
GOLDEN_PATH = EVAL_DIR / "golden.jsonl"
CASE_DIR = RESULTS_DIR / "groundedness_cases"
REVIEW_PATH = RESULTS_DIR / "groundedness_manual_review.csv"
SUMMARY_PATH = RESULTS_DIR / "rel305_manual_review_summary.json"
OUTPUT_PATH = EVAL_DIR / "reports" / "retrieval_benchmark_v0.1.md"
MODES = ("dense", "hybrid", "hybrid_rerank")
MODE_LABELS = {
    "dense": "Dense",
    "hybrid": "Hybrid (RRF)",
    "hybrid_rerank": "Hybrid + reranker",
}


def load_json(path: Path):
    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_golden():
    if not GOLDEN_PATH.exists():
        raise FileNotFoundError(f"Missing golden questions: {GOLDEN_PATH}")
    rows = [json.loads(line) for line in GOLDEN_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError("golden.jsonl is empty")
    return rows


def load_retrieval_report(expected_count: int):
    report = load_json(REPORT_PATH)
    for mode in MODES:
        if mode not in report:
            raise ValueError(f"Benchmark report is missing mode: {mode}")
        records = report[mode].get("questions", [])
        if len(records) != expected_count:
            raise ValueError(f"{mode} has {len(records)} questions; expected {expected_count}")
        for key in ("recall_at_1", "recall_at_3", "recall_at_5", "mrr_at_5", "p50_ms", "p95_ms"):
            if key not in report[mode].get("summary", {}):
                raise ValueError(f"{mode} summary is missing {key}")
    return report


def load_groundedness():
    case_files = sorted(CASE_DIR.glob("REL-Q*.json"))
    if len(case_files) != 10:
        raise ValueError(f"Expected 10 groundedness records, found {len(case_files)} in {CASE_DIR}")
    records = [load_json(path) for path in case_files]
    ids = [record["id"] for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate groundedness question IDs")
    for record in records:
        if "judgment" not in record or "groundedness_score" not in record:
            raise ValueError(f"Groundedness case {record['id']} has not been judged")
    scores = [record["groundedness_score"] for record in records if record["groundedness_score"] is not None]
    return records, scores


def summarize_manual_review(expected_ids: set[str]):
    if not REVIEW_PATH.exists():
        raise FileNotFoundError(f"Missing manual review CSV: {REVIEW_PATH}")

    with REVIEW_PATH.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"question_id", "claim", "judge_status", "human_verdict", "missed_claims", "answer_relevant", "review_notes"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"CSV missing columns: {sorted(required - set(reader.fieldnames or []))}")
        rows = list(reader)
    if not rows:
        raise ValueError("The manual review CSV contains no claim rows")

    answers = {}
    counts = Counter()
    missed_claim_rows = 0
    for line_no, row in enumerate(rows, start=2):
        qid = (row["question_id"] or "").strip()
        verdict = (row["human_verdict"] or "").strip().lower()
        relevant = (row["answer_relevant"] or "").strip().lower()
        missed = (row["missed_claims"] or "").strip()
        notes = (row["review_notes"] or "").strip()
        if qid not in expected_ids:
            raise ValueError(f"CSV row {line_no}: unexpected question_id {qid!r}")
        if verdict not in {"agree", "disagree", "uncertain"}:
            raise ValueError(f"CSV row {line_no}: human_verdict must be Agree, Disagree, or Uncertain")
        if relevant not in {"yes", "no", "partial"}:
            raise ValueError(f"CSV row {line_no}: answer_relevant must be Yes, No, or Partial")
        if not missed or not notes:
            raise ValueError(f"CSV row {line_no}: fill missed_claims and review_notes (use 'None' when appropriate)")
        if qid in answers and answers[qid] != relevant:
            raise ValueError(f"Conflicting answer_relevant values for {qid}")
        answers[qid] = relevant
        counts[verdict] += 1
        if missed.lower() not in {"none", "no", "n/a", "na"}:
            missed_claim_rows += 1
    if set(answers) != expected_ids:
        raise ValueError(f"Manual review does not cover all 10 questions. Missing: {sorted(expected_ids - set(answers))}")

    certain = counts["agree"] + counts["disagree"]
    summary = {
        "questions_reviewed": len(answers),
        "claims_reviewed": len(rows),
        "agree": counts["agree"],
        "disagree": counts["disagree"],
        "uncertain": counts["uncertain"],
        "agreement_among_certain": counts["agree"] / certain if certain else None,
        "agreement_out_of_all": counts["agree"] / len(rows),
        "rows_reporting_missed_claims": missed_claim_rows,
        "answer_relevance": dict(Counter(answers.values())),
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main():
    golden = load_golden()
    retrieval = load_retrieval_report(len(golden))
    groundedness_records, scores = load_groundedness()
    case_ids = {record["id"] for record in groundedness_records}
    review = summarize_manual_review(case_ids)

    def fmt_metric(mode, key):
        value = retrieval[mode]["summary"][key]
        if key.startswith("recall"):
            return f"{value * 100:.1f}%"
        if key == "mrr_at_5":
            return f"{value:.3f}"
        return f"{value:,.0f} ms"

    table = ["| Metric | Dense | Hybrid (RRF) | Hybrid + reranker |",
             "|---|---:|---:|---:|"]
    for key, label in (("recall_at_1", "Source Recall@1"),
                       ("recall_at_3", "Source Recall@3"),
                       ("recall_at_5", "Source Recall@5"),
                       ("mrr_at_5", "Source MRR@5"),
                       ("p50_ms", "p50 request latency"),
                       ("p95_ms", "p95 request latency")):
        table.append(f"| {label} | " + " | ".join(fmt_metric(mode, key) for mode in MODES) + " |")

    dense_rows = {r["id"]: r for r in retrieval["dense"]["questions"]}
    hybrid_rows = {r["id"]: r for r in retrieval["hybrid"]["questions"]}
    rerank_rows = {r["id"]: r for r in retrieval["hybrid_rerank"]["questions"]}
    fixed = [qid for qid, case in dense_rows.items()
             if case["recall_at_1"] == 0 and rerank_rows[qid]["recall_at_1"] == 1]
    fixed_lines = []
    for qid in fixed:
        d, h, r = dense_rows[qid], hybrid_rows[qid], rerank_rows[qid]
        fixed_lines.append(
            f"- **{qid}** (expected `{d['expected_source']}`): "
            f"Dense top source `{(d['retrieved_sources'] or ['none'])[0]}`; "
            f"Hybrid top source `{(h['retrieved_sources'] or ['none'])[0]}`; "
            f"reranked top source `{(r['retrieved_sources'] or ['none'])[0]}`."
        )
    if not fixed_lines:
        fixed_lines = ["- No Dense top-1 misses were corrected by reranking in this run."]

    relevant = review["answer_relevance"]
    agreement_certain = (f"{review['agreement_among_certain']:.1%}" if review["agreement_among_certain"] is not None
                         else "Not defined (no certain judgments)")
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    generator_models = sorted({r.get("answer_model", "unspecified") for r in groundedness_records})
    judge_models = sorted({r.get("judge_model", "unspecified") for r in groundedness_records})

    markdown = f"""# Relay — Retrieval Benchmark v0.1

**Ticket:** REL-306  
**Generated:** {generated_at}  
**Environment:** Local development; authenticated evaluation tenant

## Executive summary

Evaluated **{len(golden)} golden questions** based on **{len({r['expected_source'] for r in golden})} fictional knowledge-base documents**, comparing Dense, Hybrid RRF, and Hybrid + Cross-Encoder reranking. Each mode completed {len(golden)} measured queries. The reranked pipeline improved source Recall@1 on this small corpus, with increased median response latency. These findings are **specific to this test corpus**, not a general production benchmark.

## Method

- Same evaluation tenant, question set, and uploaded KB documents across all modes.
- Dense retrieval uses Ollama embeddings and Qdrant; Hybrid fuses Dense and PostgreSQL full-text results using Reciprocal Rank Fusion; the reranked mode scores Hybrid candidates with a local Cross-Encoder.
- Request up to 20 **chunks** per query, map each hit's `document_id` to its original filename, and deduplicate filenames preserving first occurrence. Report **document/source-level** metrics (not chunk-level relevance).
- There is one labeled expected source per question: Recall@K therefore behaves as source-level hit rate. MRR@5 is based on first occurrence of the correct source among the top five unique documents.
- p50 and p95 are nearest-rank percentiles of measured client-side HTTP request durations; one warmup request per mode is excluded. Latency includes API/network and retrieval work but **not** answer generation.

## Retrieval results

{chr(10).join(table)}

**Interpretation:** The small nine-document corpus reaches 100% source Recall@3 for all modes, which limits discrimination between strategies. Dense and Hybrid have the same measured source accuracy. Hybrid + reranker changes top-1 accuracy from {fmt_metric('hybrid','recall_at_1')} to {fmt_metric('hybrid_rerank','recall_at_1')}, but p50 latency rises from {fmt_metric('hybrid','p50_ms')} to {fmt_metric('hybrid_rerank','p50_ms')}.

## Failure analysis

{chr(10).join(fixed_lines)}

A passage's higher rank after reranking does not imply that the initial retriever failed to find the evidence; in these cases the correct source was already among the returned candidates. Inspect chunk text before assigning a definitive semantic explanation.

## Answer groundedness (separate, small sample)

- **{len(groundedness_records)}** selected questions with saved evidence, generated answers and LLM-judge evaluations.
- Answer models in saved records: `{', '.join(generator_models)}`.
- Judge models in saved records: `{', '.join(judge_models)}`.
- Average **LLM-judged claim-support fraction**: **{mean(scores):.3f}** over {len(scores)} answers with scored factual claims. This is **not** a verified ground-truth accuracy estimate.

### Human review

- Questions reviewed: **{review['questions_reviewed']}**; claim rows reviewed: **{review['claims_reviewed']}**.
- Agree: **{review['agree']}**; disagree: **{review['disagree']}**; uncertain: **{review['uncertain']}**.
- Human–judge agreement among **certain** verdicts: **{agreement_certain}**. Share of all claim rows marked Agree: **{review['agreement_out_of_all']:.1%}**.
- Rows where reviewer reported missed claims: **{review['rows_reporting_missed_claims']}**.
- Answer relevance across distinct questions: **Yes {relevant.get('yes',0)}**, **Partial {relevant.get('partial',0)}**, **No {relevant.get('no',0)}**.

Human-review agreement measures consistency with the reviewer, not proof that every answer is correct. Inspect any disagreements, missed claims, or answers marked Partial/No before describing this evaluation as fully validated.

## Limitations and next experiments

1. Only nine fictional KB documents and 45 questions: results may not generalize to larger or harder corpora.
2. Single expected document per question; no multi-document or unanswerable questions, and no per-chunk relevance labels.
3. Groundedness judged on only ten selected answers; LLM-judge errors and missed claims are possible.
4. Models, chunking, host hardware, index state and run-to-run variance influence latency. No formal repeated-run confidence intervals were measured.
5. Hybrid has not demonstrated a source-level accuracy advantage over Dense on this dataset.
6. Next: expand corpus diversity, add ambiguous and no-answer questions, capture model/hardware versions, repeat latency runs, and test the judge with intentionally unsupported claims.

## Reproduce

```powershell
# In the Relay project root, with services and evaluation tenant running:
python -m pytest tests/test_evaluation_metrics.py -v
python -m evals.evaluate
python -m evals.groundedness_batch

# Review the existing groundedness_manual_review.csv by hand.
# Do not rerun prepare_manual_review unless you want to overwrite that CSV.
python -m evals.publish_benchmark
```

Fresh benchmark and groundedness runs require the appropriate evaluation JWT and local Ollama models. They overwrite or reuse local artifacts depending on script checkpoint behavior; verify matching dataset and tenant before comparing runs. **Never commit JWTs or any secret environment variables.**

## Source artifacts

- `evals/golden.jsonl` and `evals/kb/` — golden questions and corpus.
- `evals/results/rel305_report.json` — per-question retrieval results and aggregate metrics.
- `evals/results/groundedness_cases/` — generation, evidence, and judge outputs.
- `evals/results/groundedness_manual_review.csv` — human review.
- `evals/results/rel305_manual_review_summary.json` — computed manual-review counts.
"""
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(markdown, encoding="utf-8")

    print("=== REL-305 Manual Review ===")
    print(f"Questions reviewed: {review['questions_reviewed']}")
    print(f"Claims reviewed: {review['claims_reviewed']}")
    print(f"Agree / Disagree / Uncertain: {review['agree']} / {review['disagree']} / {review['uncertain']}")
    print(f"Agreement among certain verdicts: {agreement_certain}")
    print(f"Groundedness sample mean: {mean(scores):.3f}")
    print(f"Manual review summary: {SUMMARY_PATH}")
    print(f"Benchmark report: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
