
# REL-402 — PostgreSQL Query Optimizations

## Query 1: Tenant-Scoped Chunk Listing

### Objective
Retrieve the first 50 chunks for a tenant,
ordered by document ID and chunk position.

### Before Optimization
- Query: Tenant JOIN with kb_chunks
- Index used: ix_chunks_tenant_document
- Plan: Bitmap Heap Scan + Sort + Limit
- Rows produced before sorting: 50,000
- Approximate time: 126.7 ms

### Changes
1. Created composite index:
   ix_chunks_tenant_doc_position
   (tenant_id, document_id, position)

2. Rewrote the query to resolve the tenant ID
   using a scalar subquery.

### After Optimization
- Index used: ix_chunks_tenant_doc_position
- Plan: InitPlan + ordered Index Scan + Limit
- Rows returned by index scan: 50
- Execution time: 0.873 ms
- No explicit Sort operation

### Result
The optimized query ran approximately 145x faster
than the original measurement.

Note: Both the query structure and index usage
changed. Cache state may also have influenced
timings. Further repeated measurements would be
needed to isolate each factor.



## Query 2: Document Chunk Listing

### Objective
Retrieve the first 50 chunks of a specific document,
ordered by position and scoped to the correct tenant.

### Before
- Index: ix_chunks_tenant_document
- Plan: Bitmap Heap Scan + Sort + Limit
- Rows scanned: 1,000
- Execution time: 6.496 ms

### Optimization
- Rewrote tenant lookup using a scalar subquery.
- Reused the composite index:
  ix_chunks_tenant_doc_position
  (tenant_id, document_id, position)

### After
- Index: ix_chunks_tenant_doc_position
- Plan: Index Scan + Limit
- Rows produced by index scan: 50
- Execution time: 0.934 ms
- No separate Sort operation

### Result
Approximately 7x faster in this comparison.
Further repeated measurements are recommended.



## Query 3: Tenant-Scoped Full-Text Search

### Objective
Search knowledge chunks using PostgreSQL full-text search,
returning only results belonging to the requested tenant.

### Before
- Execution time: 22.438 ms
- Index: ix_chunks_content_fts
- Text matches: 800
- Tenant table scans: 800
- Plan: Bitmap Heap Scan + Nested Loop + Sort

### Optimization
Replaced the tenant JOIN with a scalar subquery
that resolves the tenant ID once.

### After
- Execution time: 8.053 ms
- Index: ix_chunks_content_fts
- Text matches: 800
- Tenant table scans: 1
- Rows after tenant filtering: 400
- Final results: 50
- Plan: InitPlan + Bitmap Heap Scan + Sort

### Result
The rewritten query was approximately 2.8x faster
in the observed measurements.

Note: Further repeated measurements are needed
to account for caching and execution variability.
