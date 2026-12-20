# Relay — Multi-Tenant AI Support Backend

Relay is a **backend and AI engineering project** for customer-support operations. It combines retrieval-augmented generation (RAG), a resilient LLM gateway, and a tool-using agent to help generate support responses using company knowledge and business data.

## Key Features

- **Multi-tenant API:** JWT authentication, tenant-scoped tickets and documents, and automated isolation tests.
- **Hybrid RAG:** Dense search with Qdrant, PostgreSQL full-text search, Reciprocal Rank Fusion (RRF), and cross-encoder reranking.
- **LLM gateway:** Provider abstraction, task-based model routing, retries with backoff, model fallback, and circuit breakers.
- **Streaming and metering:** SSE support-response drafts, model usage events, latency tracking, available token counts, and versioned prompts.
- **Custom agent loop:** Structured LLM decisions, Pydantic argument validation, registered tool execution, conversation history, and step limits—implemented without an agent framework.
- **Tenant-safe agent tools:** Knowledge-base search, ticket-history retrieval, and read-only order lookup. Tenant identity comes from trusted backend context, not model-generated arguments.
- **Safe refund stub:** A validated refund request contract that **does not issue payments**; human approval is planned.
- **Agent audit trail:** Database records for agent runs, ordered model/tool steps, final answers, and failures.

## Tech Stack

**Python · FastAPI · Pydantic · PostgreSQL · SQLAlchemy · Alembic · Qdrant · Ollama · Docker · pytest**

## How the Agent Works

```text
Customer request
    -> AgentRunner asks the model for a structured decision
    -> Validate the decision and tool arguments
    -> Execute an allowed, tenant-scoped tool
    -> Return the tool result to the model
    -> Repeat until a final answer or the step limit
    -> Record execution in the audit trail (when configured)
```

## Testing

From the project root, with dependencies and test services configured:

```bash
python -m pytest -v
```

The project includes unit and database-backed tests for tenant isolation, retrieval, model-gateway behavior, agent tool calls, and audit records. Scripted/mock model providers make agent behavior testable without a running LLM server.

## Project Status

**Active development - implemented and tested in the development environment.** The custom agent and its tools have been validated primarily with mocks and isolated database tests .


