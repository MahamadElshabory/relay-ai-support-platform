
# REL-403 — Database Connection Pooling

## Objective
Manage PostgreSQL connections efficiently and prevent
uncontrolled connection creation.

## Configuration
- pool_size: 5
- max_overflow: 5
- pool_timeout: 30 seconds
- pool_recycle: 1800 seconds
- pool_pre_ping: True

## Why these values?
- Keep up to 5 reusable connections.
- Allow 5 temporary connections during increased demand.
- Limit waiting for an available connection to 30 seconds.
- Recycle older connections when checked out.
- Check connections before reusing them.

These are initial local development settings, not
production capacity recommendations.

## Test Results
- Pool initialized successfully.
- SELECT 1 executed successfully.
- Connection returned to the pool.
- Six-connection test passed.
- No connections left checked out after cleanup.

## Conclusion
Relay uses a controlled SQLAlchemy connection pool.
The maximum is 10 checked-out connections per engine.
