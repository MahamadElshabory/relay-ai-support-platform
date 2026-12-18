
# ADR-001: Redis Failure Policy

## Context
Relay uses Redis for:
- Search result caching
- Per-tenant rate limiting

Redis may become temporarily unavailable.

## Decision

### Search Cache
Fail open.

If Redis is unavailable, bypass caching and
perform normal retrieval using PostgreSQL
and Qdrant.

### Rate Limiting
Fail open for the current search endpoint.

If Redis is unavailable, allow the request
to continue rather than returning an error.

## Reason
Search availability is prioritized over
caching and rate-limit enforcement.

## Trade-offs
- Searches may become slower.
- Rate limits cannot be enforced during an outage.
- Document changes during an outage may leave
  older cached results accessible after recovery
  until their TTL expires.

## Test
1. Stop Redis.
2. Send a search request.
3. Verify HTTP 200 when retrieval is healthy.
4. Restart Redis.

## Result
Redis outage test passed.

## Future Improvements
- Add Redis outage monitoring.
- Add alerts for rate-limiter bypass.
- Strengthen cache invalidation after outages.
- Reconsider fail-open behavior for sensitive endpoints.
