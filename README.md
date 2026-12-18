# Relay — AI-Powered Customer Support Backend

Relay is an ongoing backend engineering project for building a **multi-tenant, AI-assisted customer support system**. It combines retrieval-augmented generation (RAG) with a reliable model gateway to help generate customer-support response drafts.

## Key Features

- **Multi-tenant API:** Authentication and tenant-scoped access to support tickets and knowledge-base data.
- **Hybrid RAG:** Dense vector retrieval, PostgreSQL full-text search, reciprocal rank fusion (RRF), and cross-encoder reranking.
- **LLM gateway:** Provider abstraction, task-based model routing, and mock providers for testing.
- **Fault tolerance:** Timeouts, bounded retries with backoff, model fallback, and circuit breakers.
- **Streaming:** Server-Sent Events (SSE) for incremental AI-generated drafts.
- **Usage tracking:** Per-tenant model usage, latency, available token counts, estimated API cost, and versioned prompts.

## Tech Stack

**Python · FastAPI · PostgreSQL · SQLAlchemy · Alembic · Qdrant · Ollama · Docker · pytest**

## Engineering Focus

Relay is designed to explore practical backend and AI engineering topics: separation of concerns, testability, tenant isolation, retrieval quality, resilience to dependency failures, and observability. Automated tests use mock LLM providers so core behavior can be verified without relying on a running model server.

## Run Tests

With the project dependencies and test environment configured:

```bash
python -m pytest -v
```

## Project Status

**In development.** The RAG pipeline and Sprint 5 model gateway have been implemented and tested. Agent tool-calling capabilities are planned next. Live Ollama integration still requires end-to-end validation.
