# REL-304: Golden retrieval dataset (v1)

This fixture represents an invented support knowledge base. Policies are intentionally fictional.

## Contents

- `golden.jsonl`: 45 fixed questions, each with one expected source filename.
- `kb/*.md`: 9 version-controlled source documents with explicit policy facts.
- `../tests/test_golden_dataset.py`: lightweight structure/consistency checks.

## How to use

1. Register/login as ONE evaluation tenant using the existing Relay API.
2. Upload all nine `evals/kb/*.md` files through `POST /documents` (form-data file field).
3. Save which `document_id` was returned for each filename. The IDs are generated at upload and **are not** part of the golden labels.
4. Run `python -m pytest tests/test_golden_dataset.py -v` to validate the static dataset.
5. In REL-305, retrieve results for each question and map returned `document_id` -> filename before comparing against `expected_source`.

**Not yet implemented in REL-304:** automatic uploads, evaluation of Recall@K/MRR/latency, and LLM judgment. Those belong to REL-305. No test here proves that the retriever finds the correct document; it verifies only dataset structure and source availability.

## Design trade-off

Each question has a single *expected document*, not a chunk ID, because chunks and generated UUIDs can change when ingestion is repeated. Some questions are adjacent to other policy topics, which makes retrieval less trivial than matching 9 distinct keywords. The corpus is intentionally small for learning; score improvements on it are not evidence of real-world production quality. Review and expand with ambiguous, multi-document, negative, and out-of-scope cases later.
