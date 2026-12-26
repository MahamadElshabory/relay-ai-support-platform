
# Relay — Multi-Tenant AI Support Backend

Relay is a **backend and AI engineering project** for customer-support operations, combining retrieval-augmented generation (RAG), a resilient LLM gateway, and a secure tool-using AI agent.

Built with a focus on **multi-tenant isolation, LLM reliability, agent security, and production-oriented backend architecture**.

## Key Features

### Multi-Tenant Backend
- JWT authentication and tenant-scoped access.
- Ticket, document, and user management.
- Tenant isolation enforced at the database and service layers.
- Automated authorization and cross-tenant security tests.

### Hybrid RAG Pipeline
- Dense vector retrieval using Qdrant and Ollama embeddings.
- Sparse retrieval using PostgreSQL full-text search.
- Hybrid retrieval through Reciprocal Rank Fusion (RRF).
- Cross-encoder reranking to improve document relevance.
- Retrieval evaluation using a golden dataset and ranking metrics.

### Resilient LLM Gateway
- Provider abstraction and task-based model routing.
- Automatic retries with exponential backoff.
- Model fallback and circuit breakers.
- Configurable HTTP timeouts.
- Server-Sent Events (SSE) for streaming responses.
- Token usage, latency, and cost estimation.
- Versioned prompt templates.

### Custom AI Agent
A tool-using agent implemented without an agent framework.

- Structured model decisions validated using Pydantic.
- Tool registry and strict argument validation.
- Knowledge-base search, ticket-history retrieval, and order lookup.
- Multi-step tool execution with conversation context.
- Configurable step limits and execution deadlines.
- Persistent audit records for agent runs, decisions, and failures.

### Agent Reliability and Security
- Tool permission policies and authorization checks.
- Prompt-injection defenses for customer messages and retrieved content.
- Trusted server-side tenant context.
- Single repair attempt for invalid tool arguments.
- Bounded retries for transient model and explicitly retry-safe tool failures.
- Deadline-aware HTTP requests and PostgreSQL queries.
- Structured failure handling with safe error codes.
- Automated security and failure-mode testing.

### Human-in-the-Loop Refund Workflow
Sensitive actions require explicit authorization.

- Refund requests create pending approval records.
- Authorized reviewers can approve or reject requests.
- Separation of duties prevents requesters from approving their own refunds.
- Tenant-scoped approval and execution permissions.
- Approved refunds use simulated execution with idempotency protection.
- Duplicate execution is prevented through database constraints.

**No real payment processing or external money transfers are performed.**

## Tech Stack

**Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic

**Databases:** PostgreSQL, Qdrant

**AI / ML:** Ollama, RAG, Cross-Encoder Reranking

**Infrastructure:** Docker, HTTPX

**Testing:** pytest, Mock Providers, Database Integration Tests

## How the Agent Works

```text
Customer Request
      |
      v
Untrusted Input Handling
      |
      v
AgentRunner
      |
      v
LLM Structured Decision
      |
      v
Pydantic Validation
      |
      v
Permission and Tenant Checks
      |
      v
Tool Execution
      |
      +--> Knowledge Base Search
      |
      +--> Ticket History
      |
      +--> Order Lookup
      |
      +--> Refund Approval Request
      |
      v
Tool Result Returned as Untrusted Data
      |
      v
Next Decision / Final Answer
      |
      v
Audit Trail and Execution Status
```

### Reliability Controls

Agent runs enforce step limits, cooperative deadlines, and bounded retries.

Network requests and supported PostgreSQL operations use timeout budgets. Arbitrary blocking code is not guaranteed to be forcibly interrupted.

Sensitive tools are excluded from automatic retries unless explicitly proven safe.

## Testing

Run the test suite from the project root:

```bash
python -m pytest -v
```

The test suite covers:

- Authentication and tenant isolation.
- Dense, sparse, and hybrid retrieval.
- Model routing, fallback, retries, and circuit breakers.
- Agent tool execution and argument validation.
- Human approval and simulated refund execution.
- Prompt-injection and cross-tenant attack scenarios.
- Deadline propagation and timeout handling.
- Failure-mode security and audit logging.

Tests primarily use deterministic mock providers and isolated database fixtures. Optional integration tests exercise real Ollama models and PostgreSQL concurrency.

