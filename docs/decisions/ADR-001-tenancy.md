# ADR-001 — Tenant isolation

**Status:** Accepted (Sprint 0)

## Decision
Use shared PostgreSQL tables with mandatory `tenant_id` ownership for every tenant-owned row.
Authenticate with JWT; look up the user again in the database before deriving a trusted `TenantContext`.
Never use tenant IDs from request bodies, URLs, LLM tool arguments, or search input to establish ownership.
Access tenant-owned database rows through `TenantRepository` (which always filters by `tenant_id`).
Qdrant searches include a mandatory tenant payload filter and vector deletion uses tenant + document IDs.
Future Redis keys, Kafka event handlers, and agent tools must preserve this boundary.

## Tradeoffs
Shared tables reduce operational complexity but create a high consequence for missed filters. Defend with
centralized repository methods, boundary tests, review, and (future improvement) PostgreSQL RLS.
Cross-tenant requests return 404 to avoid revealing other tenants' object existence.
