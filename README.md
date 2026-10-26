# Relay — Sprints 0–2

Multi-tenant AI support operations platform. This repository implements foundational APIs, tenant isolation, synchronous PDF/Markdown ingestion, and a tenant-filtered dense retrieval baseline. **Not yet implemented:** hybrid search, model routing, agents, Kafka workers, rate limits, caching, tracing, deployment. Redpanda and Redis are provisioned now for later sprints.

## Requirements
- Windows / PowerShell or Linux terminal
- Python **3.12** and Docker Desktop
- Ollama installed on your host (`ollama pull nomic-embed-text`)

## Quick start (PowerShell)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env: replace JWT_SECRET with a secure random value before use.
docker compose up -d
ollama pull nomic-embed-text
alembic upgrade head
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs. Start `ollama serve` if it is not already running. Docker supplies Postgres, Redis, Qdrant, Redpanda. The API runs on the host.

### Try it
1. `POST /auth/register` to register one tenant and its first user. Repeat to create a second tenant.
2. `POST /auth/login` and copy the returned JWT into Swagger **Authorize**.
3. `POST /tickets` to create a ticket (classification/agent not implemented yet).
4. `POST /documents` to upload a `.md` or text-based `.pdf` file. Ingestion is **synchronous**.
5. `POST /knowledge/search` to run tenant-filtered dense retrieval.
6. Sign in as a different tenant and verify that tickets, documents, and search results are isolated.

## Tests and quality
```powershell
pytest -q
ruff check .
black .
pre-commit install
```
The tests use isolated in-memory SQLite + deterministic fake embeddings and a fake vector store. They do not require running Docker, Ollama, or external network services. The production configuration uses PostgreSQL + Qdrant + Ollama. The CI pipeline runs tests and linting on pushes/PRs.

## Ticket mapping
- **REL-001:** Python 3.12, repository folders, git ignore, env example
- **REL-002:** Docker Compose: Postgres/Redis/Qdrant/Redpanda; Ollama on host
- **REL-003:** pytest, Ruff, Black, pre-commit
- **REL-004:** GitHub Actions CI
- **REL-005:** [ADR-001](docs/decisions/ADR-001-tenancy.md)
- **REL-101–106:** tenant models, migration, JWT, TenantContext, repository, boundary tests
- **REL-201–206:** upload, extraction/chunking, embeddings, Qdrant, dense retrieval, tenant tests

## Caveats / follow-up hardening
- Do **not** deploy with example database password or `dev-only-change-before-deploy` JWT secret.
- The first Alembic revision creates the six current tables; review any later migrations before applying them.
- PDF support is for text-based documents; scanned PDFs need OCR (not part of Sprint 2).
- Models/embeddings are not semantic benchmarked until Sprint 3.
- The synchronous two-datastore write to PostgreSQL + Qdrant is **not atomic**. Current code attempts cleanup on failures. Sprint 8 introduces durable event-driven ingestion; production hardening may need an outbox/reconciliation strategy.
- Source-level completeness does not mean external Docker/Ollama/GitHub integrations were verified on your machine. Run the smoke tests after starting infrastructure.


## Code organization (Vault-inspired)

- `app/api/routes/`: HTTP endpoints (authentication, tickets, documents).
- `app/api/dependencies.py`: validated JWT + trusted tenant context.
- `app/models/`: one SQLAlchemy entity per file. `common.py` contains ID/time helpers.
- `app/schemas/`: Pydantic request models grouped by feature.
- `app/services/`: focused document, embedding, vector and retrieval operations.
- `app/repositories/tenant.py`: single tenant-scoped data-access helper.
- `tests/`: feature-focused test modules with shared fixtures.

This is a **structural refactor**, not a feature update. Ingestion remains synchronous until Sprint 8, and the architecture intentionally avoids extra controllers/managers/factories.
