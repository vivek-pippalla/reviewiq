# Phase 2 database

The API uses a bounded SQLAlchemy PostgreSQL pool and request-scoped sessions. Alembic is the schema authority. Apply `0001_core` explicitly with `alembic upgrade head`; startup does not run migrations.

| Table | Contract |
|---|---|
| `users` | Unique normalized email, Argon2id hash, active flag, and database-constrained admin/analyst/support roles. |
| `products` | UUID identity and unique stable external ID. The catalog can change name, category and description. |
| `audit_events` | Actor, entity, request ID, event, timestamp and sanitized metadata. Product events contain changed field names. The database rejects updates, deletes and truncation. |
| `model_runs` | Batch or individual LLM-call lineage. LLM calls require actual provider and prompt identity. Unknown token counts stay null. Retries may reference another run. `job_id` is nullable and indexed with no foreign key in this phase. |

Product writes and their audit events share one transaction. Losing the audit write rolls back the product change. The downgrade drops Phase 2 data and is intended for disposable database verification. The Phase 3 migration will add the ingestion job foreign key after creating its target table.

## Phase 3 ingestion

`0002_ingestion` creates `ingestion_jobs`, `ingestion_request_keys`, `ingestion_job_records`, `reviews` and `support_tickets`, then links the existing nullable `model_runs.job_id` after the ledger exists. Ticket `mock_order_id` remains nullable with no FK. Downgrade removes the new link and tables. Databases with invalid pre-existing nonnull model-run job references need data review before applying this migration.

The file checksum and source namespace identify repeat uploads. Each row's source identity determines whether content is new, duplicate or conflicting. PostgreSQL commits source rows, outcomes and counters together in batches of 50. The upload volume preserves original bytes; PostgreSQL retains raw text and hashes, job and actor lineage. Ingestion never edits existing source rows.

PostgreSQL owns the job state. RQ delivery is retried by the worker's maintenance scan. Sixty-second DB leases renew between batches, and stale generations cannot write. Automatic retry has a three-attempt budget per cycle and backoff with jitter. Manual retries preserve prior attempt audit events and accepted, duplicate and conflict outcomes. Evaluation jobs cannot have ingestion rows, counts or partial state and have no execution route in Phase 3.

## Release schema

Alembic head is `0009_review_index_jobs`. `0007_phase_merge` joins review search and support branches before evaluation and indexing jobs. Later migrations add the job, order and evaluation relationships described historically above. The diagram shows the main foreign-key paths. Request IDs also correlate events that have no foreign key to each other.

```mermaid
erDiagram
    USERS ||--o{ INGESTION_JOBS : requests
    INGESTION_JOBS ||--o{ INGESTION_JOB_RECORDS : records
    INGESTION_JOBS ||--o{ MODEL_RUNS : tracks
    INGESTION_JOBS ||--o| EVALUATION_RUNS : executes
    PRODUCTS ||--o{ REVIEWS : identifies
    REVIEWS ||--o{ REVIEW_PREDICTIONS : versions
    REVIEWS ||--o{ REVIEW_SUMMARIES : summarizes
    REVIEWS ||--o{ REVIEW_ASPECTS : labels
    REVIEW_ASPECTS ||--o{ REVIEW_ASPECT_EVIDENCE : supports
    REVIEWS ||--o| REVIEW_SEARCH_INDEX : indexes
    INGESTION_JOBS ||--o| DOCUMENTS : ingests
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : contains
    USERS ||--o{ RETRIEVAL_RUNS : requests
    PRODUCTS ||--o{ SUPPORT_TICKETS : concerns
    MOCK_ORDERS o|--o{ SUPPORT_TICKETS : references
    SUPPORT_TICKETS ||--o{ SUPPORT_ACTIONS : versions
    SUPPORT_ACTIONS ||--o| APPROVALS : decides
    USERS ||--o{ AUDIT_EVENTS : acts
```

Review and document search use 384-dimensional vectors and English FTS. PostgreSQL recreates index definitions as part of logical restore. Source bytes are kept on the upload volume. [Recovery procedure](../development/LOCAL_STARTUP.md)
