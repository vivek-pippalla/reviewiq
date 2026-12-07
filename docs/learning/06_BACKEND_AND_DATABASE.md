# API, database and background work

## Request and identity

[create_app](../../backend/app/main.py) registers routers and error handling. Request middleware attaches bounded request and correlation IDs to responses and logs. FastAPI dependencies acquire a database session, validate the bearer token and enforce route permissions. During sign-in the backend checks an Argon2id password hash, uses Redis throttling and issues a signed, expiring JWT. The API resolves the active user and role from the database. A signature protects integrity; it does not encrypt claims. Clearing the Streamlit session removes the browser token without individually revoking previously issued tokens. See [security.py](../../backend/app/security.py), [routes.py](../../backend/app/routes.py) and the [API reference](../architecture/API.md).

## Durable relationships

```mermaid
erDiagram
    PRODUCT ||--o{ REVIEW : receives
    REVIEW ||--o{ PREDICTION : has
    REVIEW ||--o{ ASPECT : has
    ASPECT ||--o{ EVIDENCE : supports
    DOCUMENT ||--o{ CHUNK : contains
    TICKET ||--o{ SUPPORT_ACTION : records
    JOB ||--o{ JOB_RECORD : records
    JOB ||--o{ MODEL_RUN : traces
```

The diagram shows conceptual relationships. Use the [schema reference](../architecture/DATABASE.md) and [migrations](../../backend/migrations/versions/) for actual names and cardinalities. Constraints preserve identity and lineage. Transactions tie business changes to their durable evidence. Parameter binding supplies data to fixed SQL shapes. For a product and time window, the negative percentage uses negative **resolved** reviews divided by reviews with a known resolved polarity. Unknown counts are reported separately. [analytics.py](../../backend/app/analytics.py)

## Upload and retry

Uploads persist a checksum and generated storage key, then create durable work. CSV validation distinguishes file errors from row outcomes. RQ handles delivery, while database leases and claim tokens prevent stale workers from publishing results under a newer attempt. The dispatcher reconciles jobs and uses bounded retry. Ingestion persists batches and outcome counts. [ingestion_csv.py](../../backend/app/ingestion_csv.py) · [ingestion_dispatch.py](../../backend/app/ingestion_dispatch.py) · [ingestion_work.py](../../backend/app/ingestion_work.py)

Conceptual pseudocode for reading the implementation:

```text
validate upload and persist durable source/ledger
reconcile eligible ledger entries with delivery queue
worker claims a current attempt
process bounded units and persist outcomes under that claim
on failure, record retry eligibility or terminal state
```

**Interview question:** Why keep a ledger if Redis carries the queue? Delivery can be repeated or interrupted. Durable state tracks what happened and who can finish an attempt. A single synchronous transaction across parsing, model calls and HTTP would hold resources longer. The ledger adds reconciliation and operational complexity in exchange.

## Concurrency worked scenarios

Idempotency means an identified repeat has the same business effect, not that the network delivered it once. A source identity with unchanged content can be a duplicate; the same identity with changed content is a conflict. Database constraints arbitrate concurrent requests; a preliminary application lookup alone is race-prone.

In [ingestion_work.py](../../backend/app/ingestion_work.py), `claim` atomically transitions queued work, increments attempts and sets a 60-second lease/token. `process` checks state, token and expiry and locks the ledger row before each batch of 50. Suppose worker A pauses, its lease expires and B receives a new claim. When A resumes, its token check fails; it cannot publish under B's attempt. The queue may redeliver, but the durable state fences stale work. `fail_attempt` uses bounded attempts and exponential delay plus jitter. Permanent failure or the third attempt ends that cycle; retries are not unlimited.

Transactions provide all-or-nothing grouped writes. They do not make all application work serializable automatically. Under PostgreSQL's ordinary READ COMMITTED behavior, separate statements may observe different committed state; locks and constraints protect the specific invariants. Model calls are kept outside long-held business transactions, with a version/reservation check when results return. This avoids locking rows throughout CPU generation, at the cost of explicit stale-result handling.

Support example: two operators open revision 1. A edits to revision 2. B submits approval for revision 1. `support.current` rejects the stale action/revision with 409, rather than approving the new text. An exact idempotent decision replay can return the recorded decision; a conflicting repeat cannot silently change it. Compare [support.current/edit/decide](../../backend/app/support.py).

Exercise: put source insertion and its outcome counter in separate commits, then crash between them. The counter can disagree with source state. The actual batch transaction avoids that split. A synchronous single-request pipeline is simpler, but holds resources and couples HTTP latency to inference; a full distributed workflow engine adds complexity unnecessary for this release.
