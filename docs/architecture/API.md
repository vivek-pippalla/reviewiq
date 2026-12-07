# API

The Phase 1 API binds to localhost through Compose. OpenAPI is available at `/openapi.json` and Swagger UI at `/docs`.

| Endpoint | Result |
|---|---|
| `GET /health/live` | HTTP 200 with `{"status":"ok"}`. Does not access databases or the queue. |
| `GET /health/ready` | HTTP 200 if the configured PostgreSQL database has pgvector enabled and Redis responds. Otherwise HTTP 503. The JSON body includes status and per-dependency checks. |

Responses carry `X-Request-ID` and `X-Correlation-ID`. The API accepts 1–64 character IDs with letters, digits, dots, underscores and hyphens, starting with a letter or digit. Missing or invalid request IDs are replaced, and the correlation ID defaults to the request ID. Generic errors use `{code,request_id}` without dependency exception details.

## Phase 2

All paths below are relative to `/api/v1`. Protected endpoints accept an Authorization Bearer token. The API resolves role and active status from the database on each request.

| Route | Access and behavior |
|---|---|
| `POST /auth/login` | Email and password. Returns bearer token and lifetime. Invalid credentials return 401, throttled requests return 429, and unavailable signing or login-throttle configuration returns 503. |
| `GET /auth/me` | Active authenticated users. Returns ID, email and role. Missing or invalid tokens return 401, and a disabled account returns 403. |
| `GET /products` | All active authenticated roles. UUID cursor pagination with limit 1–100. |
| `POST /products` | Admin only. Creates a product and returns 201. Duplicate external ID returns 409. |
| `PATCH /products/{id}` | Admin only. Changes name, category or description. Stable external ID is immutable. Unknown product returns 404. |

JWTs use HS256 with a developer-supplied signing key, fixed issuer and audience, and a default 15-minute lifetime. Auth is unavailable without a signing key. Argon2id uses 64 MiB memory, three passes and parallelism two; the service admits two concurrent password checks per API process. Redis caps login attempts per client address. Keep this demo service on localhost.

## Phase 3

| Route under `/api/v1` | Access and behavior |
|---|---|
| `POST /ingestions/reviews` | Analyst/admin. Multipart `file`, `source_system`, optional `idempotency_key`. Returns 202 and a job Location header. |
| `POST /ingestions/tickets` | Support/admin. Same multipart contract. |
| `GET /jobs` | Admin. Filter by state or kind, with UUID cursor and bounded page size. |
| `GET /jobs/{id}`, `GET /jobs/{id}/records` | Owner/admin. Unavailable/private jobs return 404. Records use row-number cursor, bounded limit and optional outcome filter. |
| `POST /jobs/{id}/retry` | Admin. `{"mode":"failed_only"}` queues rejected or unfinished rows. Ineligible jobs return 409. Annotation reprocessing is deferred. |
| `POST /tickets` | Support/admin. Supply product UUID and original ticket text, plus optional external ticket ID and mock order reference. Require `Idempotency-Key` when there is no external ID. Exact replay returns the original ticket; conflicting requests return 409. |

Review columns: `external_review_id,product_external_id,review_text,rating`; optional `reviewed_at,source`. Ticket columns: `external_ticket_id,product_external_id,ticket_text`; optional `order_reference,created_at`. Uploads accept UTF-8 with optional BOM, at most 10 MiB and 10,000 rows. Source/product identifiers are bounded, text is limited to 20,000 characters and preserved as submitted, ratings are integers 1–5, and timestamps require an offset. Structural errors fail before queueing; row errors provide codes without exposing raw text. For durably queued files, 202 remains valid if RQ is unavailable. Poll the job to see its actual outcome.

## Phase 6 APIs (implementation; review pending)

All new routes require an active admin/analyst. Existing GET /reviews adds query (literal case-insensitive substring, 1-2000 chars) and aspect (exact open key); existing UUID cursor, deterministic ordering and response remain intact.

GET /api/v1/analytics/{overview,aspects,trends,compare}: required pipeline_version, date_from and date_to (timezone-aware); optional product_ids (up to two), aspect, category plus mapping_version, bucket=day|month. Compare requires exactly two existing products. Returns frozen Metrics with catalog, filters, data_as_of, query_version and rows containing metric_id, Decimal value, unit, numerator/denominator, dimensions and available/empty/unavailable status. Zero count is zero; percentage with zero denominator is null. Unknown pipeline 409, unknown products 404, malformed combinations 422. Five-year window cap. Aspect output is bounded to 200 keys; narrow filters if exceeded.

POST /api/v1/reviews/search: same filters plus query, method=vector|lexical|union and top_k=1..10. Persists ordered hit references, excerpts, pipeline/result version and retrieval ranks in retrieval_runs. Returns retrieval_run_id and hits. Empty results are persisted. Query embedding failure returns 503; excessive tokenizer input returns 422.

POST /api/v1/intelligence/ask: same analytical filters plus question. Supported exact phrases (case-insensitive, optional final question mark): How many reviews; What percent are negative; Review counts; Sentiment percentages; Review trends; Aspect metrics; Compare products. Append "and explain why" for mixed SQL/review evidence. Qualitative grammar: "Why/What do/are customers ...". Supply products/aspects/time via typed filters, not inferred names. Other questions return unsupported without SQL/provider invocation. Returns sql_metrics and numeric_text independently from qualitative_text, citations, retrieval_run_id and model_run_id. Status may be answered, unsupported, insufficient_evidence, retrieval_unavailable or generation_unavailable. Consumers render numeric values only from sql_metrics/numeric_text; model prose never supplies metric fields.

## Release API map

Use the running FastAPI OpenAPI schema at `/openapi.json` or the interactive `/docs` for exact request bodies, enums and response fields. The Streamlit client uses these same HTTP contracts. Service readiness and liveness are available at `/health/ready` and `/health/live`.

| Activity | Routes under `/api/v1` |
| --- | --- |
| Review ingestion and enrichment | `POST /ingestions/reviews`, `GET /jobs/{job_id}`, `GET /reviews`, `POST /reviews/{review_id}/enrich` |
| Review evidence | `POST /reviews/index`, `POST /reviews/search`, `POST /intelligence/ask` |
| Approved knowledge | `POST /documents`, `POST /documents/{identity}/approve`, `POST /retrieval/search`, `POST /knowledge/ask` |
| Support operations | `POST /tickets`, `POST /tickets/{id}/classify`, `POST /tickets/{id}/drafts`, `PATCH /tickets/{id}/drafts/{action_id}`, `POST /tickets/{id}/drafts/{action_id}/decision`, `GET /tickets/{id}` |
| Evidence and operations | Evaluation submissions and runs, model-run monitoring and administrator audit timeline are listed in OpenAPI. |

A ticket requires an external ID or an idempotency key. Draft generation requires the current ticket version. A decision requires the expected draft revision. Unsupported questions, inaccessible resources, provider failure and stale decisions have explicit statuses. [Support contract](../development/PHASE7_SUPPORT.md)
