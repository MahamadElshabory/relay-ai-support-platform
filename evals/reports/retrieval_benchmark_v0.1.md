# Relay — Retrieval Benchmark v0.1

**Ticket:** REL-306  
**Generated:** 2026-11-28 16:35 UTC  
**Environment:** Local development; authenticated evaluation tenant

## Executive summary

Evaluated **45 golden questions** based on **9 fictional knowledge-base documents**, comparing Dense, Hybrid RRF, and Hybrid + Cross-Encoder reranking. Each mode completed 45 measured queries. The reranked pipeline improved source Recall@1 on this small corpus, with increased median response latency. These findings are **specific to this test corpus**, not a general production benchmark.

## Method

- Same evaluation tenant, question set, and uploaded KB documents across all modes.
- Dense retrieval uses Ollama embeddings and Qdrant; Hybrid fuses Dense and PostgreSQL full-text results using Reciprocal Rank Fusion; the reranked mode scores Hybrid candidates with a local Cross-Encoder.
- Request up to 20 **chunks** per query, map each hit's `document_id` to its original filename, and deduplicate filenames preserving first occurrence. Report **document/source-level** metrics (not chunk-level relevance).
- There is one labeled expected source per question: Recall@K therefore behaves as source-level hit rate. MRR@5 is based on first occurrence of the correct source among the top five unique documents.
- p50 and p95 are nearest-rank percentiles of measured client-side HTTP request durations; one warmup request per mode is excluded. Latency includes API/network and retrieval work but **not** answer generation.

## Retrieval results

| Metric | Dense | Hybrid (RRF) | Hybrid + reranker |
|---|---:|---:|---:|
| Source Recall@1 | 95.6% | 95.6% | 100.0% |
| Source Recall@3 | 100.0% | 100.0% | 100.0% |
| Source Recall@5 | 100.0% | 100.0% | 100.0% |
| Source MRR@5 | 0.978 | 0.978 | 1.000 |
| p50 request latency | 2,968 ms | 2,879 ms | 3,387 ms |
| p95 request latency | 3,120 ms | 3,124 ms | 3,498 ms |

**Interpretation:** The small nine-document corpus reaches 100% source Recall@3 for all modes, which limits discrimination between strategies. Dense and Hybrid have the same measured source accuracy. Hybrid + reranker changes top-1 accuracy from 95.6% to 100.0%, but p50 latency rises from 2,879 ms to 3,387 ms.

## Failure analysis

- **REL-Q026** (expected `payments_and_invoices.md`): Dense top source `gift_cards.md`; Hybrid top source `gift_cards.md`; reranked top source `payments_and_invoices.md`.
- **REL-Q030** (expected `payments_and_invoices.md`): Dense top source `gift_cards.md`; Hybrid top source `gift_cards.md`; reranked top source `payments_and_invoices.md`.

A passage's higher rank after reranking does not imply that the initial retriever failed to find the evidence; in these cases the correct source was already among the returned candidates. Inspect chunk text before assigning a definitive semantic explanation.

## Answer groundedness (separate, small sample)

- **10** selected questions with saved evidence, generated answers and LLM-judge evaluations.
- Answer models in saved records: `gemma2:2b`.
- Judge models in saved records: `qwen2.5:3b`.
- Average **LLM-judged claim-support fraction**: **1.000** over 10 answers with scored factual claims. This is **not** a verified ground-truth accuracy estimate.

### Human review

- Questions reviewed: **10**; claim rows reviewed: **10**.
- Agree: **10**; disagree: **0**; uncertain: **0**.
- Human–judge agreement among **certain** verdicts: **100.0%**. Share of all claim rows marked Agree: **100.0%**.
- Rows where reviewer reported missed claims: **0**.
- Answer relevance across distinct questions: **Yes 10**, **Partial 0**, **No 0**.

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
