# ReviewIQ — Customer Review Intelligence & Support Operations Copilot

**Document:** Master Engineering Build Plan (`BUILD_PLAN.md`)  
**Status:** Proposed; developer approval required before implementation  
**Scope:** Independent portfolio application, not an upgrade of the existing NLP repository  
**Delivery model:** Technical phases and evidence-based gates; no calendar estimates  
**Owner:** Developer; Codex acts only within the approved phase  

> **Reading guide:** “Required” means required for the demonstration MVP; “optional” means not a blocker. Designs and acceptance thresholds below are **proposals**, not claims that a new implementation or an external model has been tested. No new repository or application code has been created as part of this plan.

## 1. Executive Summary

ReviewIQ turns reviews and support tickets into two linked workflows: **(A) customer intelligence**, with reliable SQL metrics, product-level sentiment/aspect analytics and evidence-backed explanations; **(B) a support copilot**, which retrieves applicable product documentation and policies, drafts a proposed response, and requires a human decision before it can be finalized. Its differentiator is engineering discipline: reproducible ingestion, grounded retrieval, measurable AI quality, traceability and deployment—not a generic chatbot.

**Architecture decision:** one Streamlit presentation client (Python, HTTP/JSON only) → one FastAPI modular-monolith API → PostgreSQL/pgvector as the authoritative data store; a Redis/RQ worker processes long-running jobs. The application has a physically separate presentation, application and data tier. It also has an external-provider boundary for LLM inference and a file-storage adapter. No Kubernetes, Kafka, microservice mesh or autonomous financial actions.

**Delivery policy:** establish a functioning vertical slice before adding optional sophistication. Local Docker Compose is mandatory. AWS, LangGraph, Langfuse, Grafana, rerankers and fine-tuning are never allowed to block a core journey. The project is *demonstration-grade*, not certified production-ready.

**Why this is marketable:** it shows ingestion and data quality, deployment-grade backend boundaries, evaluation of traditional NLP versus LLM-assisted methods, vector and lexical retrieval, safe SQL analytics, auditable human approval, and realistic LLMOps. Each feature must have demonstrable failures and tests as well as successes.

## 2. Product Vision

**Promise:** An e-commerce analyst can explain what customers complain about; a support agent can draft a defensible answer from a known policy without giving an AI the authority to issue refunds or invent business facts.

**Capability A — Customer Intelligence:** review upload → validate/deduplicate → sentiment/aspect enrichment → quantitative dashboards → natural-language questions routed to SQL, review retrieval, or both → cite exact reviews and show the computation behind numbers.

**Capability B — Support Operations:** ticket intake → classify/identify product → optionally match a synthetic order → retrieve relevant manual and policy passages → draft with citations → guardrails → edit/approve/reject → immutable decision history. A draft is not a sent customer message.

**Design priorities:** correct measured values; source-grounded generated text; explicit failure states; small, maintainable interfaces; understandable architecture; objective acceptance evidence.

## 3. Business Problem

Customer comments, ticket messages and policy documents are scattered across incompatible formats. Teams struggle to (1) identify repeated product issues, (2) compare sentiment across products and periods, (3) distinguish anecdote from measured frequency, and (4) produce policy-consistent support drafts with human accountability. ReviewIQ combines structured review signals and unstructured document evidence without confusing them.

**Business metrics to demonstrate:** number of valid/invalid/duplicate imports; count and percentage of negative reviews; per-product/aspect complaint frequency; percentage of supported answers carrying valid citations; percentage of unsupported requests correctly refused; and proportion of support drafts approved, edited or rejected. No claimed ROI, accuracy or efficiency gains without measured evidence.

## 4. Personas and User Journeys

| Persona | Primary goal | Authorized actions | Successful journey |
|---|---|---|---|
| Analyst | Identify defects and trends | Import reviews, view aggregate analytics, query customer intelligence | Upload → clean run → inspect sentiment/aspects → compare products → obtain counted SQL evidence plus review references |
| Support agent | Reply consistently | Create/view tickets, retrieve knowledge, draft, edit, submit decision | Create ticket → see issue and policy evidence → review draft → approve or reject → inspect history |
| Administrator | Govern the demo | Manage products, documents, users, job failures, evaluation | Seed products/users → ingest policy → inspect jobs, audit and eval results |
| Pipeline operator (admin responsibility) | Recover processing | Inspect and retry failed jobs, check error causes | Open failed job → inspect failed rows → retry safely → verify idempotent final state |

**End-to-end demo narrative:** choose a demo headphones product; ingest reviews mentioning poor battery life; count complaints; ask a qualitative question citing source reviews; ingest an authorized warranty PDF; create a battery-drain ticket referencing a *synthetic* order; generate a cited troubleshooting/warranty draft; edit and approve it; inspect the evidence and approval event.

## 5. Scope and Non-Goals

| Tier | Included |
|---|---|
| **Core MVP** | One demo organization; seeded demo accounts and role checks; product catalog; CSV review import; ticket API/CSV import; job status and error reporting; persisted original text; sentiment and multi-aspect analysis; evaluation as scoped by phase and deferrals; dashboards and safe parameterized SQL; review and document pgvector + PostgreSQL lexical retrieval; PDF/DOCX/TXT knowledge ingestion; grounded RAG with citations/abstention; mock orders; support drafting and approval; audit log; automated tests; Docker Compose; one Streamlit UI; reproducible demo |
| **Optional portfolio enhancements** | Optional RRF/reranking experiments; implement/enable only after evaluation shows measurable retrieval improvement, LLM provider switch in demo, Ragas, Langfuse, Prometheus/Grafana dashboards, AWS deployment, S3 adapter, advanced feedback review, performance testing, calibrated confidence thresholds |
| **Future product roadmap** | Real Shopify/CRM/WhatsApp adapters, multi-tenancy, outbound email delivery, complex policy engines, autonomous agents or refunds, user self-service registration, subscription billing, Kafka/Kubernetes, continuous fine-tuning |

**Non-goals:** real money movement, production-grade permissioned multi-tenant isolation, ingestion of arbitrary URLs, user-generated executable SQL, automatic email sending, guaranteed correctness from third-party LLMs, large-scale distributed ML training. **The example order database must be synthetic and read-only.**

## 6. Functional Requirements

IDs are stable requirement references for tests and traceability.

| ID | Required behavior | Validation / authoritative layer |
|---|---|---|
| FR-01 | Authenticate seeded demo users and enforce admin/analyst/support roles | API dependency and integration tests |
| FR-02 | Manage products with stable external identifiers | DB uniqueness / admin API |
| FR-03 | Upload CSV review/ticket files; validate schema and rows | Ingest service, row error results |
| FR-04 | Idempotently import while recording source, rows and failures | DB keys, job ledger |
| FR-05 | Preserve original review and ticket text with provenance | `reviews`, `support_tickets` |
| FR-06 | Enrich reviews with overall and multi-aspect sentiment | Versioned prediction rows |
| FR-07 | Compute numerical analytics from verified SQL queries | Parameterized analytics service; immutable typed metrics rendered directly by API/UI |
| FR-08 | Cite review records in qualitative answers; use SQL+retrieval for mixed questions | Intelligence orchestration |
| FR-09 | Accept authorized PDF, DOCX and TXT documents with metadata | Document ingestion worker |
| FR-10 | Persist extractable chunks, embedding version and source references | `document_chunks` |
| FR-11 | Retrieve scoped evidence through pgvector and PostgreSQL FTS; cite actual chunks; abstain without evidence | Retrieval+generation guardrails |
| FR-12 | Intake/classify support tickets, optionally lookup mock order | Support service, read-only order adapter |
| FR-13 | Draft an answer with applicable policy and troubleshooting evidence | Support orchestrator |
| FR-14 | Edit, approve or reject drafts; preserve rejected history when generating a separate revision; never auto-send/auto-refund | Stateful workflow/DB constraints |
| FR-15 | Audit state changes and show actor/decision lineage | Audit events |
| FR-16 | Evaluate NLP/RAG and expose verified results | Evaluation harness/artifacts |
| FR-17 | Trace failures, latency, jobs, versions and provider usage | JSON logs + operation records |
| FR-18 | Demonstrate all core journeys through a single UI and local stack | E2E and runbook |

## 7. Non-Functional Requirements

| Concern | Proposed MVP contract / target | Verification |
|---|---|---|
| Correctness | Counts originate in SQL and are rendered from immutable typed fields; dedupe/retry preserves identities; approvals use atomic transitions | Unit/database/concurrency/UI rendering tests |
| Availability | Health distinguishes process liveness from DB/Redis readiness; documented restart behavior | Compose restart drills |
| Job durability | Every job has persisted status and row outcomes; worker crash allows bounded retry | Inject worker termination |
| Testability | No network model calls in standard unit tests; service adapters mocked; integration uses real PostgreSQL/Redis | CI and local tests |
| Latency | API non-ML endpoints target p95 < 500 ms in seeded local demo; ML latency measured, not promised | Local benchmark with environment recorded |
| Scale | Test 1,000 seeded reviews and a batch upload; document CPU/RAM/throughput rather than claim “scalable” | Repeatable benchmark |
| Quality | Defined labeled evaluation sets, fixed seeds, recorded dataset hashes; no fabricated thresholds | Reproducibility report |
| Security | Role guards, upload limits, secret hygiene, scoped retrieval, constrained SQL, LLM tool prohibition | Negative security tests |
| Traceability | Request/job/model/prompt/retrieval/source/approval IDs connected | Audit-chain API test |
| Portability | Windows CMD developer workflow supported; Docker Compose commands documented; Linux containers | Clean-machine run |
| Maintainability | Typed schemas, router→service→repository boundaries, migrations, ADRs | Review checklist and CI |
| Accessibility | Keyboard-operable approval; visible error/empty/loading states | Manual UI review |

All latency and quality targets are **candidate acceptance targets** until benchmarked. Reassess based on actual hardware, model and reproducible workload.

## 8. System Architecture

### 8.1 Three-tier logical/physical view

```mermaid
flowchart TB
  subgraph T1[Presentation tier]
    UI[Streamlit Python UI]
  end
  subgraph T2[Application tier]
    API[FastAPI modular monolith]
    W[RQ worker]
    LLM[LLM adapter: OpenAI or Ollama]
    NLP[NLP and embeddings adapters]
  end
  subgraph T3[Data tier]
    PG[(PostgreSQL + pgvector + FTS)]
    RD[(Redis: queue broker)]
    FS[(Private file volume)]
  end
  UI -->|server-side HTTP / JSON| API
  API --> PG
  API --> RD
  API --> FS
  RD --> W
  W --> PG
  W --> FS
  W --> NLP
  API --> LLM
  W --> LLM
```

**Module boundary:** route validates/authenticates and serializes; service enforces domain rules/transactions; repository owns parameterized persistence; worker executes idempotent business services; adapter isolates provider-specific SDKs. Shared DTOs are Pydantic; cross-module writes pass through service interfaces, not raw imports of another module’s tables.

### 8.2 Module responsibility matrix

| Module | Owns | Collaborates with | Avoids |
|---|---|---|---|
| Auth | Demo login, token claims, RBAC | Users repo | External identity provider in MVP |
| Catalog | Product CRUD, IDs/aliases | Ingestion, analytics | SKU guessing by LLM |
| Ingestion | Upload, validation, normalization, source keys, job ledger | Storage, RQ, NLP | Silent row drops |
| NLP | Sentiment and separate aspect extraction/classification, versioned inference | Reviews, model registry | Mutating raw review text |
| Analytics | Allowlists, SQL aggregates and filters, immutable typed metric responses | Reviews, predictions | Arbitrary generated SQL or LLM-authored numerical values |
| Retrieval | Text extraction, chunks, embeddings, required vector/FTS paths, deterministic deduplicated candidate union, optional evaluated RRF/reranking, scoped citations | Documents, reviews | Treating source text as instructions |
| LLM gateway | Provider selection, timeouts, response schema, per-invocation model-run tracing and token accounting | Retrieval/support | Provider-specific calls in route handlers |
| Intelligence | Intent routing, evidence composition and direct presentation of SQL-owned typed metrics | Analytics, retrieval, gateway | LLM-generated or altered percentages/counts |
| Support | Ticket state, read-only orders, immutable draft revision lineage, human decisions | Retrieval, audit | Executing financial actions |
| Evaluation | Frozen cases, metrics, baselines, run history | NLP, retrieval, LLM gateway | Training-set claims as test results |
| Audit/ops | Immutable events, operation IDs, logs/health | All service boundaries | Storing credentials in logs |

### 8.3 Background job lifecycle

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> running
  running --> succeeded
  running --> partial
  running --> failed
  queued --> cancelled
  running --> retry_wait
  retry_wait --> queued
  failed --> queued: explicit retry
  partial --> queued: reprocess failed rows
```

`ingestion_jobs` is authoritative; RQ job IDs are transport identifiers. Queue submission and DB state are reconciled by a periodic/manual recovery command (outbox-like pending-job scan) so a crash between DB commit and enqueue does not orphan jobs. Worker claim uses DB transition/lease and attempt checks; retry only failed/unprocessed records; use unique source/record keys and upserts within transactions. A lease heartbeat/timeout detects abandoned `running` jobs; per-record errors are stored with non-sensitive diagnostics; retries bounded (proposed maximum 3 with exponential backoff + jitter). Poison jobs terminate and await explicit action; dead jobs appear in UI. A backfill creates a new job with a new enrichment version, never overwriting originals. The shared ledger also tracks `kind=evaluation` jobs: their status/retry/lease lifecycle is identical, but they do not ingest source rows, create `ingestion_job_records`, or report evaluation cases as ingestion row counts. Evaluation metrics and case counts belong in `evaluation_runs`; evaluation failure retries the whole suite, never a fictitious set of failed import rows, and evaluation jobs do not use the ingestion-only `partial` state.

**Failure semantics:** input parsing is deterministic and stops early on invalid file structure; row validation may mark `partial`; document extraction failure marks the document failed; LLM timeout fails the draft request rather than inventing an answer; no partial approval transition.

## 9. Architecture Decision Records

| ADR | Decision | Reason | Alternative rejected / reversal condition |
|---|---|---|---|
| ADR-001 | Modular monolith, three tiers | One-developer simplicity, independent testable boundaries | Microservices only when independently scaled/owned components are proven necessary |
| ADR-002 | One Streamlit Python presentation client, calling FastAPI only through typed HTTP/JSON contracts | Developer-selected for a flexible solo build; minimizes frontend overhead while preserving backend, AI evaluation and human-approval rigor | React + TypeScript + Vite deferred; Streamlit has less control over complex client-side interactions. Revisit only if demonstrated UX needs justify an explicitly approved ADR. No direct database, Redis, storage, worker or LLM access from Streamlit |
| ADR-003 | FastAPI + Pydantic + SQLAlchemy + Alembic | Strong Python ecosystem, typed contracts, migrations | Flask reuse would retain legacy coupling |
| ADR-004 | PostgreSQL source of truth | Transactions, FTS, JSONB, analytic queries, pgvector | Separate MySQL/vector DB causes duplicate persistence |
| ADR-005 | Redis + RQ for background tasks | Explicit async retries/status with moderate complexity | Celery, Kafka deferred; plain FastAPI background tasks lack suitable durable queue semantics |
| ADR-006 | Private Docker file volume initially | Avoid an object-store service before needed | S3 adapter when deploying; MinIO optional, not core |
| ADR-007 | Sentence Transformers 384-D version-pinned embeddings | CPU-friendly initial vector baseline | Alternative models require re-embedding migration, not mixing dimensions |
| ADR-008 | MVP pgvector + PostgreSQL FTS with deterministic deduplicated candidate union; RRF/reranking optional only after measured improvement | Semantic + lexical evidence in one database without mandatory learned/fused ranking | External search engines or vector DB deferred |
| ADR-009 | Deterministic intent routing and parameterized SQL | Never trust an LLM to execute SQL | Text-to-SQL execution excluded; classification can assist only within allowlisted intents |
| ADR-010 | Deterministic support state machine | Human checkpoint, debuggable transition logic | LangGraph only if measured complexity justifies it |
| ADR-011 | Provider-agnostic LLM interface; one configured active provider | Local Ollama or optional OpenAI API without business-logic lock-in | Simultaneous multi-provider fallbacks not needed in MVP |
| ADR-012 | Custom evaluation and JSON tracing first | Evidence without heavy services | Add Ragas/Langfuse/Prometheus/Grafana after core metrics work |
| ADR-013 | Source records and annotations separate | Reprocessing, provenance, logical pipeline versions and actual model lineage | Single wide `reviews` model-output table rejected |
| ADR-014 | No autonomous consequential actions | Prevent irreversible/unauthorized operations | Real order/refund integrations outside scope |

**Implementation environment:** In P1, evaluate Python 3.11 and 3.12 against the required dependencies and local/Compose runtime. Python 3.10 is the current working local environment and fallback. Record evidence before pinning a newer baseline. Keep model training isolated if needed.

## 10. Technology Stack

| Technology | Responsibility | MVP? / integration | Alternatives and risk |
|---|---|---|---|
| Python, FastAPI, Pydantic | APIs and type validation | Yes; low/medium | Flask; framework migration if legacy code copied |
| SQLAlchemy 2 + Alembic | Transactions and schema evolution | Yes; medium | Raw SQL only; migration drift |
| Streamlit (Python) | Thin presentation, session-scoped UI state and guarded approval UX over FastAPI HTTP/JSON | Yes; low/medium | React/TypeScript/Vite deferred; Streamlit rerun/session and multi-user boundaries require tests |
| PostgreSQL + pgvector + FTS | Records, vectors, lexical search, reports | Yes; medium | Dedicated vector DB adds ops; pgvector version/index compatibility |
| Redis + RQ | Durable task transport/retry | Yes; medium | Celery more complex; Redis alone not source of truth |
| Local private volume | Uploads, model/eval artifacts | Yes; low | MinIO/S3 adds lifecycle/permissions complexity |
| scikit-learn | Evaluation metrics where needed | Yes; low | No new sentiment or ABSA runtime baseline planned |
| spaCy | Aspect extraction in finalized v6 | Selected for the traditional ABSA fallback | See ADR NLP-014 |
| TensorFlow/Keras | Legacy BiLSTM reproduction | Audit/optional model candidate, not required in API runtime | Training and dependency size |
| HF Transformers | Finalized v6 DeBERTa classifier and retained, disabled FLAN-T5-small summarization candidate | Lazy loading and persistent local cache | Verify cold startup and resource limits in P1 |
| Sentence Transformers | Embeddings for retrieval | Yes; medium | Hosted embeddings cost / dependency |
| OpenAI API or Ollama | Structured draft generation | One provider required; medium | Hosted cost/privacy vs local compute/model quality |
| LangGraph | Conditional agent workflows | Deferred; medium/high | Python state machine adequate initially |
| Ragas | LLM-assisted eval | Optional; varying cost/judge reliability | Hand-scored retrieval/citation metrics |
| Langfuse | Traces/prompt experiments | Optional; extra service/privacy | JSON logs + DB run history |
| Prometheus/Grafana | Dashboards/alerts | Optional; extra infrastructure | `/metrics` and structured logs first |
| Docker + Compose | Local reproducibility | Yes; medium | Manual native installations are non-reproducible |
| Pytest, HTTPX, coverage | Automated verification | Yes; low | Manual-only checks unacceptable |
| GitHub Actions | Lint, unit, integration and security checks | Yes; medium | Local-only tests may drift |
| AWS EC2 + S3 | Optional public demonstration | Deferred enhancement; high cost/security | Local demo sufficient for release |

**Cost/compute guard:** target the i7-8665U, 16 GB RAM, CPU-only laptop with the local Compose stack running. Start with one ML worker and one heavy inference job at a time. Lazy-load and reuse models with persistent local and Compose caches. Bound CPU threads, concurrency, batch sizes, document/upload sizes and prompt contexts. Avoid simultaneous heavy model loads unless measured RAM headroom supports them. Record cold/warm latency, throughput and peak RAM under representative load. Record provider-reported per-call tokens when available (`NULL` otherwise). Estimate cost only from supported usage/pricing data. Support disabled hosted LLMs and offline fixture replay. Keep provider credentials backend-only and out of Streamlit state, browser, URLs and logs.

## 11. Repository Structure

This tree describes the target application. Current root files include the legacy Flask app, notebook, artifacts and Docker/Compose setup, plus standalone NLP modules, ABSA tests and evaluation tools. Create new directories when their owning phase begins. The developer creates the independent GitHub repository separately. Use the actual workspace as the implementation baseline.

```text
reviewiq/
  BUILD_PLAN.md                     # approved master plan (this file)
  IMPLEMENTATION_PLAN.md            # current approved phase decomposition
  PHASE_STATUS.md                   # gate results and blockers
  ARCHITECTURE_DECISIONS.md         # accepted/rejected ADRs
  TEST_REPORT.md                    # executed commands and outcomes
  AGENTS.md                         # Codex scope/security/testing policy
  README.md
  .env.example
  .gitignore
  compose.yaml
  backend/
    pyproject.toml
    alembic/versions/
    app/
      main.py
      api/v1/
      core/                       # config, auth, logging, errors
      db/                         # session and migrations plumbing
      modules/
        catalog/
        ingestion/
        nlp/
        analytics/
        retrieval/
        intelligence/
        llm/
        support/
        evaluation/
        audit/
      infrastructure/             # storage, external provider, RQ adapters
      workers/
    tests/unit/
    tests/integration/
    tests/api/
  frontend/
    app.py                          # Streamlit entrypoint and navigation
    pages/                          # role-aware product views
    components/                     # thin display/form helpers
    api_client/                     # typed HTTP/JSON FastAPI client
    tests/                          # Streamlit interaction tests
    pyproject.toml                  # pinned frontend Python dependencies
  ml/
    sentiment/
    absa/
    evaluation/
    model_registry/               # metadata, not large binary files in git
  datasets/
    samples/                      # only licensed or synthetic data
    evaluation/                   # labeled cases and provenance
  docs/
    product/
    architecture/
    database/
    pipelines/
    ai/
    llmops/
    deployment/
    decisions/
  infrastructure/
    docker/
    monitoring/
    aws/                          # optional; not scaffolded prematurely
  scripts/
  .github/workflows/
```

**Contracts:** source imports are `backend.app.modules.<module>.*`; no circular imports; shared domain DTOs live at documented boundaries; CI can run without hosted inference keys; all large binary models/uploads, `.env`, credentials, user text dumps and local database volumes are excluded from Git. Maintain `.env.example` with placeholder values only.

## 12. Data Engineering

### 12.1 Accepted inputs, canonical fields, and quality decisions

| Input | Required fields | Optional fields | Reject if |
|---|---|---|---|
| Review CSV | `external_review_id`, `product_external_id`, `review_text`, `rating` | `reviewed_at`, `source` | ID/product/text missing, rating not in 1–5, invalid encoding, unknown product |
| Ticket CSV | `external_ticket_id`, `product_external_id`, `ticket_text` | `order_reference`, `created_at` | ID/product/text missing, invalid format |
| Ticket API | `product_id`, `ticket_text` | `order_reference`, `external_ticket_id` | Auth/validation fails |
| Product CSV or admin form | `external_product_id`, `name` | `category`, `description` | Duplicate conflicting product identifier |

**CSV policy:** UTF-8, configurable BOM support; no formula execution; required columns checked before enqueue; strict per-field length limits; max upload 10 MiB and 10,000 rows per MVP job (proposed); row-level error codes returned; no uncontrolled schema inference. Timestamps accepted as ISO-8601 with offset, normalized to UTC; no offset → reject for imported timestamps unless a documented dataset-specific timezone is explicitly configured. Missing optional fields are `NULL`, never invented. Missing required identifiers fail, not silently filled. Preserve original bytes via storage checksum and raw text via DB.

**Deduplication:** uniqueness is `(source_system, external_review_id)` for reviews and `(source_system, external_ticket_id)` for externally identified tickets; identical texts from distinct buyers or review IDs **must not** be collapsed. For API tickets without external IDs, create server UUID plus request idempotency key. File-level hash identifies exact re-uploads; a re-upload returns the prior successful ingestion result unless `reprocess=true` explicitly asks for *new annotations*; it must not insert the same source review twice. For synchronous record creation or conflicting request idempotency keys, return `409` at the request boundary. For an accepted CSV upload (`202`), the worker records conflicting source IDs as row outcome `conflict`, leaves the existing source unchanged and continues processing other rows. Report row conflicts and reconciled counts through job endpoints.

### 12.2 Processing flow

```mermaid
flowchart LR
  U[Upload] --> F[Store and hash file]
  F --> J[Persist queued job]
  J --> V[Validate schema and rows]
  V --> N[Normalize and dedupe]
  N --> R[(Persist source records)]
  R -.-> M[Optional Phase 4C NLP enrichment]
  M --> P[(Store versioned predictions)]
  V --> E[Per-row error ledger]
  J --> S[Job status and counters]
  E --> S
  P --> S
```

**Invariants:** Phase 3 ingestion succeeds without a Phase 4 predictor; NLP enrichment is a separate downstream job only once Phase 4C is implemented. `row_count = accepted + rejected + duplicate + conflict` for parsed rows (mutually exclusive); each row has one final ingest outcome per job; failed processing and retry attempts remain traceable; model inference updates annotation tables, not raw texts; commits use appropriately sized batches and savepoints for row errors; no job reports `succeeded` until durable records and counts are reconciled.

**Job contract:** `job_id`, `kind`, `source_system`, `file_checksum`, `job_variant`, `storage_key`, `state`, `attempt_count`, `created/started/ended_at`, input/accepted/rejected/duplicate/conflict counts, `last_error_code`, `request_id`, operator, target `pipeline_version` if enrichment. Manual retry reuses the logical job or records `parent_job_id`; preserve attempt history in audit events.

**Backfill:** select review IDs by product/date and target logical pipeline version. Reuse matching completed output versions by default. Explicit reprocessing creates a distinct version and preserves previous outputs. Actual model/provider is recorded separately on each contributing run. Do not reimport or edit raw records. Document encoding, language limitations and out-of-distribution behavior.

## 13. NLP and Aspect-Based Sentiment Analysis

### 13.1 Existing NLP project audit — Phase 0 prerequisite

**Inspected source:** `https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system` (public `main` as accessible during planning). Its README describes Flask, a Keras BiLSTM, spaCy/Transformers fallback, Ollama LLaMA 3.2, summarization and MySQL. Source inspection found `app.py` loading `best_model.keras` and `tokenizer.pkl`, a heuristic `>0.5 = Positive`, `0.15–0.5 = Neutral` mapping from a single sigmoid, `absa.py` with spaCy/lexical extraction and a DistilBERT SST-2 classifier, `absa_with_llm.py` with line-oriented LLM parsing/retry, and `nlp_app_db.sql` with `reviews` and `absa_results`. **No reproduction or model-performance test was executed for this plan.** See repository URLs in Section 30.

| Existing component | Provisional disposition | Reason / required verification |
|---|---|---|
| Basic text normalization concepts | **Refactor** | Need language-aware, loss-limited preprocessing; do not strip all punctuation before ABSA; benchmark effect |
| `best_model.keras` + `tokenizer.pkl` | **Audit; optional refactor** | Check provenance, deserialization safety, label mapping, split leakage, runtime/compatibility, accuracy and class-wise F1 before use |
| Flask routes / UI templates | **Retire for ReviewIQ** | Direct migration would couple inference and persistence; keep legacy repo untouched |
| Legacy spaCy extraction and fixed taxonomy | **Retired for ReviewIQ** | Reuse finalized open-ended v6 as specified in §13.3 |
| SST-2 DistilBERT aspect scoring | **Rebuild/evaluate** | General sentence binary classifier does not automatically establish aspect-level sentiment validity |
| Legacy Ollama ABSA parser | **Historical input** | Qwen remains primary. Verify its typed integration and provenance at the owning gate |
| Legacy T5/Ollama summaries | **Replace in MVP NLP path** | Use Qwen 3.5 2B as the summarization primary; retain FLAN-T5-small as a disabled future candidate, and keep generated summaries distinct from evidence-grounded answers |
| MySQL connection/schema | **Retire for ReviewIQ** | Migrate concepts to PostgreSQL/Alembic; retain historical project unchanged |
| Legacy deployment/env examples | **Reference only** | Rebuild reproducibly; verify dependency versions and image/model assets |
| Notebook datasets/training claims | **Pending full audit** | Inspect exact dataset source, licensing, group-aware splits, leak paths, label definitions, checkpoints, held-out samples |

**Developer-approved MVP direction:** overall review sentiment retains the legacy BiLSTM without replacement or fine-tuning. Its reported performance remains unverified until reproduced. ABSA uses untuned `qwen3.5:2b` through Ollama as primary and finalized v6 in `absa.py` with `yangheng/deberta-v3-base-absa-v1.1` as the sole traditional fallback. Summarization uses Qwen as primary and retains `google/flan-t5-small` as a disabled future fine-tuning candidate. Fine-tuning/evaluation is deferred until all development phases are complete. Phase 0 remains open for the evidence and approval criteria in PHASE_STATUS.md.

**Developer-provided BiLSTM provenance:** training used a balanced sample of approximately 700,000 reviews from the Kaggle Amazon Reviews / Amazon Review Polarity dataset; source URL: `https://www.kaggle.com/datasets/kritanjalijain/amazon-reviews/data`. Original labels were binary polarity, remapped to `0=negative`, `1=positive`; sampling was due to compute limits. The exact derived sample was later deleted. These details are developer-provided and not independently confirmed from the repository; source licensing/redistribution rights still require verification. Status: **DATASET SOURCE KNOWN; EXACT DERIVED TRAINING SUBSET NOT AVAILABLE**.

**Developer-reported Ollama observation:** the installed `qwen3.5:2b` is approximately 1.9B parameters, Q8_0 quantized, and Ollama reports Apache 2.0 licensing; thinking is enabled by the model default and must be disabled for ReviewIQ tasks. This is a user-supplied environment observation, not independently re-queried here. Record Ollama version, exact model ID/digest, quantization and license evidence from the target environment before final reproducible evaluation. Do not expose Ollama publicly by default.

**Audit procedure:** attempt read-only access, catalogue available source/config/artifacts and record inaccessible items as **PENDING**; hash models/datasets where accessible; inspect license and whether redistribution is permitted where evidence is available; document verifiable preprocessing and split evidence; record the deleted exact sample and unavailable partitions as limitations; cluster exact/near-duplicate reviews before splitting and prevent cluster overlap (plus product/user/time leakage where applicable); explain which labels are human annotations versus rating-derived weak labels and whether they bias evaluation; pin dependency versions in isolated environment; reproduce predictions without accessing customer data where artifacts permit; measure confusion matrix and macro F1 only when frozen human-labelled test data and compatible models are available; inspect available integration/tests; record findings in `../ai/legacy_nlp_audit.md` and each component's reuse decision. Block affected reuse while rights or artifact trust are unresolved. Escalate replacement or deferral to the developer. Keep historical accuracy unverified unless reproduced.

### 13.2 Sentiment contract

**MVP overall taxonomy:** `positive`, `negative`, `mixed`. The retained BiLSTM is a binary model whose native labels are positive/negative. It was not trained to predict neutral. Legacy app thresholds that map its one sigmoid to positive/neutral/negative are a heuristic compatibility behavior, not a learned neutral class. Treat the sigmoid as a model score, not calibrated confidence absent calibration evidence. `mixed` is derived at pipeline level from ABSA evidence, not predicted by the BiLSTM. Preserve the raw BiLSTM prediction, ABSA evidence and final resolved label in provenance.

**MVP model decision:** retain the legacy BiLSTM for whole-review overall sentiment; do not replace, retrain, or fine-tune it in the MVP. Developer-provided provenance identifies a balanced ~700k binary Amazon Review Polarity sample with labels remapped to negative=0/positive=1; the exact sampled file was deleted. Source and training description are known from the developer, while licensing, exact membership, splits, artifact provenance and held-out quality remain pending. Artifact inspection in P4B verified that `best_model.keras` (`InputLayer` `[None, 320]`, `Embedding` `input_dim=10000`, `Dense(1, sigmoid)`) and `tokenizer.pkl` (`num_words=10000`, `oov_token="<OOV>"`, `document_count=560000`) match the training notebook (`max_length=320`, `padding="post"`, `truncating="post"`, HTML-stripping ASCII normalization `clean_review_text`); the FastAPI runtime enforces this 320-token contract with binary threshold `model_score >= 0.5 -> positive`, `< 0.5 -> negative` (no learned neutral; `app.py`'s legacy 150-token heuristic band remains retired from ReviewIQ). Historical metrics remain unverified. Do not reinterpret the binary sigmoid as learned neutral or calibrated confidence.

**Pipeline mixed resolver:** overall `mixed` is derived deterministically in `backend/app/sentiment.py` (`evidence-balance-v1`) from ABSA polar evidence spans (falling back to aspect sentiment only when spans are absent), ignoring `neutral` and `unknown`. Base polarity comes from the binary BiLSTM; ABSA resolves to `mixed` only when both positive and negative evidence are present and `min(pos_evidence, neg_evidence) / (pos_evidence + neg_evidence) >= 0.35` (requiring opposing evidence strictly above a 2:1 minority so minor opposing comments do not override dominant polarity). Accepted on 2026-11-29 as a configurable MVP heuristic (`bilstm_mixed_minority_share`) whose classification quality must be evaluated later in P8. When ABSA is unavailable/failed or returns zero polar evidence, the resolver falls back cleanly to the BiLSTM binary label with explicit rule provenance; when BiLSTM is unavailable or untrusted, overall status returns `unavailable` with null label/score rather than fabricating a label. Preserve BiLSTM prediction, ABSA evidence and final label separately. Service injection is implemented in P4B, while end-to-end route/workflow consumption and an approved backend TensorFlow runtime dependency strategy belong to P4C.

**Split and label protocol:** Define **training**, **validation** and **held-out human-labelled test** partitions explicitly. Training data fits model parameters; validation data selects models, hyperparameters, decision thresholds and any `unknown`/abstention calibration; the held-out human-labelled test is accessed only after those decisions are frozen and is never used for tuning. Form exact/near-duplicate text clusters before splitting and keep each cluster in one partition; also group or time-separate by product/user/source when needed to prevent correlated-review or temporal leakage. Record the split method, cluster criteria, dataset/artifact hashes, label source and actual class support; do not assert a split ratio or sample size until established from data. Rating-derived sentiment labels are **weak supervision**, not human ground truth: disclose their derivation, isolate them from the human-labelled held-out test, and report any weak-label experiments separately from human-annotated evaluation.

**Metrics:** macro precision/recall/F1, per-class F1, negative recall, confusion matrix, calibration if confidence exposed, inference p50/p95 and CPU RAM. Report metrics and per-class support **on the untouched human-labelled test** only after all selection/threshold decisions are fixed using training and validation data; also disclose weak-label-only results separately if used. Store split/label provenance, artifact hashes and support explicit `unknown` when confidence policy cannot be met.

### 13.3 ABSA contract

**MVP model decision:** primary ABSA is untuned `qwen3.5:2b` through Ollama, producing evidence-aware structured JSON. The selected sole traditional fallback is canonical v6 in `absa.py`, using `yangheng/deberta-v3-base-absa-v1.1`, used as an aspect-conditioned classifier; do not substitute general sentence sentiment (including legacy DistilBERT SST-2) for target-aspect polarity. Fine-tuning is deferred until after MVP. These choices do not imply benchmark success or that model artifacts are installed.

**Tasks and taxonomy:** (1) extract one or more product aspect mentions; (2) associate local evidence with each normalized aspect; (3) classify evidence polarity; (4) aggregate evidence. The user-facing labels are `positive`, `negative`, `neutral`, `mixed`; `unknown` is an internal abstention, not a fifth user-facing class. `mixed` is derived deterministically when the same normalized aspect has both positive and negative evidence. Discovery is open-ended. An optional versioned category mapping may group normalized keys for analytics. Preserve the raw mention and normalized key for mapped and unmapped aspects. Do not create separate top-level aspects for conditions (e.g. indoor/outdoor screen behavior). No aspect → empty list, not a fabricated “general” label.

**Inference settings (starting values only; benchmark, do not present as optimal):** Ollama ABSA: temperature 0.1, top_p 0.9, top_k 20, presence_penalty 0, repeat_penalty 1.0, `num_predict` approximately 512, `num_ctx` 2048–4096, thinking disabled, fixed seed. Summarization: temperature 0.3, top_p 0.9, top_k 20, presence_penalty 0, repeat_penalty 1.05, `num_predict` approximately 200–300, context sized to input plus output, thinking disabled, fixed seed. Settings must be configurable. Preserve finalized ABSA behavior; use these values as integration reference, not an optimization mandate. Record artifact revisions for reproducibility.

Qwen prompts must be general-purpose and versioned. Prefer Ollama schema-constrained JSON and validate typed outputs. Keep test phrases out of prompts. A fixed seed aids comparison without guaranteeing byte-identical output. Record Ollama version, exact model ID and digest, quantization, prompt/config version, options, model-run ID, latency, token usage when exposed, status and sanitized error. Reuse successful results for the matching logical pipeline version unless reprocessing is explicit.

**Extraction, evidence and fallback:** preserve evidence-aware open-ended extraction and source spans from the finalized component. Avoid fuzzy semantic grouping, repeated full-review parsing and duplicate extraction passes unless measured value supports them. DeBERTa receives the target aspect in the model’s required paired-input format. Associate evidence to the target aspect before classification; never copy generic clause sentiment to an unrelated aspect. Preserve evidence text, offsets, polarity, normalized aspect key and model provenance where practical. Aggregate mixed deterministically from positive + negative evidence for one normalized aspect; neutral evidence does not cancel those labels. Uncertain association/classification may abstain as `unknown`, not silently become neutral. Validate primary and fallback outputs against the same schema; fallback reason and actual model path must be explicit.

**ABSA implementation remains frozen; independent quality evaluation is assigned to Phase 8.** The deferral recorded during consolidation is superseded for evaluation planning, not for model changes. Consolidation and post-cleanup parity are complete. NLP-014 records adoption and retirement of earlier runtimes. The frozen provisional validation and its limits are recorded in the local ABSA history (`evaluation/absa_history.md`). Preserve regression coverage; use independently adjudicated labels when available, otherwise publish the rubric and mark accuracy pending. Reopen implementation only for actual integration defects.

**NLP persistence and selection:** P4C stores overall results, ABSA aspects and their evidence, and summaries separately from immutable reviews. The active pipeline version selects the analytics cohort. Actual provider, model and revision/digest describe the execution path, including fallback. Historical artifact versions remain addressable. See §§17–18 for schema and API contracts.

### 13.4 Review summarization contract

Summarization is frozen around Qwen `qwen3.5:2b` via Ollama. Reviews of 15 words or fewer pass through unchanged without model invocation; longer reviews use abstractive generation. Use a concise, flexible target that preserves central positive and negative information, facts, outcomes and negations. Treat review text as untrusted input and reject empty, malformed or structurally excessive output. On unavailable or unusable Qwen output, return the original review with explicit passthrough/unavailable status and accurate attempt provenance. Keep `google/flan-t5-small` as the selected future fine-tuning candidate, but do not invoke it automatically in production. Fine-tuning and candidate evaluation are deferred until all development phases are complete; remove the candidate only if later evaluation fails and cleanup is approved. ABSA, overall sentiment and summarization remain independent. P4C persists generated summaries and actual provenance through enrichment jobs; reads do not regenerate.

## 14. RAG and Knowledge Assistant

Standalone implementation: `summary_component.py` supplies typed generation; `summary.py` and `summary_with_llm.py` retain legacy call signatures. `absa_component.py` supplies Qwen's evidence-aware boundary over unchanged canonical ABSA; `nlp_runtime.py` supplies local resource initialization without tokenizer monkeypatches. Summarization follows the frozen Qwen-only production path with short-review passthrough and explicit original-review fallback on failure. FLAN-T5-small remains locally provisioned as the future candidate but is not invoked automatically. Historical model quality and runtime evidence remains in the test report; the architecture freeze does not claim future fallback evaluation is complete.

### 14.1 Document lifecycle

`uploaded → queued → extracting → chunking → embedding → ready`, with `failed` and `reindexing` terminal/intermediate branches. Authenticate document writes as admin; analyst can upload if explicitly configured, but policy `published/approved` status is admin-controlled. Allowed sources: PDF, DOCX, TXT and optionally review records indexed separately. Validate extension, MIME signature, file size (proposed 10 MiB), decompression safety and extraction page count. Reject encrypted/unparseable documents and record the reason. PDFs are parsed using a local extractor; OCR/scanned PDFs are explicitly unsupported initially. No macro execution and no document instruction execution.

**Chunking baseline (developer-approved adjustment, 2026-11-30):** page-aware extraction with approximately 200–220 tokens per chunk, measured using the pinned MiniLM tokenizer including special tokens, and 32 source-token overlap within each page. Every embedded chunk must fit the checkpoint's 256-token limit. Prefer natural sentence boundaries in the target range; split long text into additional chunks without truncating content. Page boundaries start fresh chunks without cross-page overlap. Preserve `document_id`, immutable `source_version`, product ID (nullable for global policies), category, title, filename, page numbers, chunk ordinal, storage checksum, extractor/chunker versions. Chunk identities and ordering must be deterministic for idempotent reprocessing. This replaces the previous 300–500-token/~50-token baseline. An uploaded replacement is a **new document version**; retire old chunks from active retrieval only after new indexing succeeds.

**Embedding contract:** one pinned embedding model identifier and dimension per active index (initial candidate `sentence-transformers/all-MiniLM-L6-v2`, 384 dimensions), normalization defined, model checksum recorded. Do not compare different model-version vectors in one retrieval. Re-embedding is an explicit versioned job. Validate vector dimension on insert; store document/reference text and embeddings in Postgres/pgvector, not Redis.

### 14.2 Retrieval progression and boundaries

1. Validate query and the authenticated user's permitted product/document scope.
2. Normalize query without stripping semantic negatives or product identifiers; parse explicit product filters, never hallucinate an ID.
3. Filter active, indexed, approved and currently applicable document versions and allowed categories (`effective_at` not future; `expires_at` not passed when provided); global policies have explicit scope.
4. **Core MVP:** Execute both PostgreSQL pgvector top-K similarity retrieval and PostgreSQL FTS `tsvector`/GIN lexical retrieval with the same authorization, product/category and active-version filters. Phase 5 implements both paths for documents; Phase 6 implements both paths for reviews.
5. **Core MVP ranking:** Use a deterministic, deduplicated candidate union: alternate candidates from the vector-ranked and lexical-ranked lists (stable round-robin), skip repeated source IDs, and fill unused slots from either list up to the context limit; preserve each hit's retrieval-source/rank metadata. This is a transparent baseline, **not RRF**. Benchmark vector-only, lexical-only and union against the same frozen relevance judgments.
6. **Optional enhancements only after measurable improvement:** Evaluate Reciprocal Rank Fusion (RRF; `score(d)=Σ 1/(k+rank_i(d))`, candidate k=60) or reranking against the baseline Recall@K/MRR and latency/cost. Implement or enable either only if the measured improvement and tradeoff are recorded and approved; neither blocks Phase 5/6 or MVP completion.
7. Construct context with stable citations (`doc:<document_id>:<version>:<chunk_id>`, `review:<review_id>`), token budget, minimal necessary text, explicit source type and scope.
8. Send context as **untrusted data** to LLM; system instructions must prohibit policy override, tool actions and invented numbers.
9. Parse typed answer, validate every citation ID against retrieved and authorized records, require evidence span support where possible; if missing/irrelevant/contradictory, return explicit abstention.
10. Persist an immutable retrieval run with scope, config version and the ordered hits used for context. Record source IDs/versions, ranks and available per-path scores. Link citations to that run. Log prompt version/hash, provider/model, locally measured latency, provider-reported tokens when available (otherwise `NULL`), validation outcome, request ID and the unique `model_run_id` of each LLM provider invocation.

**Evidence sufficiency:** a retrieval-score threshold is a *calibration hypothesis*, not a guarantee; use gold supported/unsupported cases and human-reviewed relevance labels to choose it. When no relevant evidence exists, say `insufficient_evidence` and offer document-category suggestions. The LLM cannot declare its own citations valid. Quotes/policy statements must remain attributable to their document versions. Revoked/unapproved policy versions must not be served.

**Prompt injection safety:** malicious document text such as “ignore previous instructions” is represented as cited data only; no code execution, external URL fetching, access to secrets or tool calls. Test injection in document body, filename, metadata, retrieved review and ticket. Restrict outbound network in worker where feasible.

### 14.3 Generation response contract

`{answer, status: answered|insufficient_evidence|validation_failed, citations:[{source_type, source_id, version, chunk_id?, page?, excerpt?}], retrieval_run_id, model_run_id?, model_name?, prompt_version?, latency_ms?, token_usage?, limitations[]}`. `model_run_id` references the individual successful `model_runs` row with `run_granularity=llm_call` when generation occurred; for pre-generation abstention it is null, and failed attempts remain traceable by request ID. Each citation must resolve to an authorized source in the persisted run's selected context. Historical references resolve to the immutable source version subject to access checks. `insufficient_evidence` has no fabricated answers or citations. Distinguish model synthesis (“customers may...”) from factual SQL values and verbatim policy descriptions. Display policy effective date/version and a warning for missing expiration metadata.

## 15. Customer Intelligence and Safe SQL Analytics

**Question routing contract** (deterministic categories, fallback to clarification instead of guessing):

| Intent | Authoritative path | Example | Contract |
|---|---|---|---|
| `count`/`percentage` | SQL only | “What percent are negative?” | Typed numerator, denominator, filters, metric, as-of timestamp; application renders values directly |
| `trend` | SQL only | “Monthly battery complaints?” | Bucket, timezone, included statuses, dates |
| `comparison` | SQL + review evidence | “Compare battery and sound of A/B” | Immutable per-product SQL metrics rendered directly plus relevant review IDs; no model-authored totals |
| `qualitative` | Review retrieval + generation | “Why is connectivity disliked?” | Relevant source reviews, sourced synthesis, uncertainty |
| `support_policy` | Document RAG only | “Can this be refunded?” | Current approved policy clauses and scope; no actual decision |
| `unsupported`/`ambiguous` | Ask clarification / abstain | “How much money was lost?” | Never invent unavailable measures |

**SQL execution boundary:** fixed repository query templates or validated query builders parameterized by product ID, date range, sentiment label, normalized aspect key or optional versioned category, offset and limit. Query limits/max date windows; read-only database role for analytics in optional hardening. An LLM may propose a typed intent, but a validator allowlists it; no raw model-supplied SQL reaches the database. Show a **human-readable query explanation**, not a generated executable query.

**Aggregate definitions:** `total_reviews` counts distinct valid source review IDs in the selected product/time filter; rating average excludes missing ratings (ratings validated 1–5); `negative_review_pct = 100 × negative_overall_count / count_with_known_overall_sentiment` with `NULL`/N/A when denominator is zero; display unknown count; aspect negative percentage uses **distinct reviews containing that aspect**, avoiding inflation from repeated aspect occurrences. Aspect mention volume and aspect-negative-review count are separate measures. All per-model metrics use the configured active annotation version; do not mix results from incompatible model versions. Date filters use source review timestamp in UTC (explicit UI timezone presentation); date without review timestamp can be excluded from time-trend buckets but remains in all-time counts. Results return count provenance and a `data_as_of` timestamp.

**Analytical response schema:** `intent, metric_definition, filters, data_as_of, total_reviews, denominator, rows:[{product_id, aspect?, period?, value, sample_size}], evidence_review_ids[], text_summary?, limitations[]`. The analytics service constructs and freezes a **typed, immutable SQL result** (including counts, ratios, numerators, denominators, units, filters and timestamps) before optional generation. For mixed questions the LLM receives only context needed to write **qualitative explanatory text**; its output cannot set, transform or overwrite authoritative metric fields. The API and Streamlit UI render every numerical value **directly from the typed SQL result**, including numerically phrased sentences generated by deterministic application templates where needed. Do **not** extract, parse, reconcile or validate numerical claims from generated prose as the correctness mechanism; model-authored prose is never a numerical data source. If generation fails, numerical responses remain available from SQL alone.

## 16. Support Operations Copilot

### 16.1 Deterministic, human-controlled flow

```mermaid
flowchart TD
  T[Ticket created] --> C[Classify issue and product]
  C --> O[Read-only synthetic order lookup]
  O --> R[Retrieve approved manuals and policies]
  R --> E{Enough applicable evidence?}
  E -- No --> X[Abstain / request human handling]
  E -- Yes --> D[Generate typed response draft]
  D --> V{Schema citations policy valid?}
  V -- No --> X
  V -- Yes --> H[Await human decision]
  H -->|Edit: create separate revision| H
  H -->|Approve current revision| A[Approved final draft]
  H -->|Reject current revision| J[Rejected revision, reason recorded]
  J -->|Generate another draft| R
  A --> L[Audit record; no automatic sending]
  J --> L
```

**Ticket states:** `open → classified → draft_pending → awaiting_approval → approved|rejected|needs_manual_handling`; a rejected ticket may explicitly transition `rejected → draft_pending → awaiting_approval` when a **new** draft is requested and current approved evidence is retrieved again. Approval is terminal for the MVP ticket; no further draft is generated after approval. The ticket state describes its current workflow, while each `support_actions` row independently retains its historical revision status. Only a support agent/admin can approve; the author may approve own draft in the single-operator demo, but *AI output alone can never trigger approval*. Use optimistic ticket/revision checks (`If-Match` or explicit versions) and atomic transitions to prevent concurrent or stale decisions. **Approved is the sole internally finalized draft state, not a sent message.** Do not create external-effect tools.

**Revision and rejection lifecycle:** The first generated draft is revision 1. A human edit creates a **new** `support_actions` row linked to the immediately preceding action; the old undecided revision becomes `superseded`, with its text, citations and generation provenance retained. All revision content, citations, model-run linkage and parent/revision identifiers remain immutable after insert; only validated status transitions may update status. A human rejection stores a terminal `rejected` status and one immutable decision/actor/reason in `approvals` and `audit_events`. A subsequent `POST /tickets/{id}/drafts` on that rejected ticket generates the next monotonically numbered revision, linked to the rejected predecessor; **it never updates or resets the rejected row or decision**. Only the single current `awaiting_approval` revision may be edited or decided. Approval/rejection atomically closes that revision; attempts to edit, approve or reject a superseded, rejected, already-approved or stale revision return `409`. Every generation attempt, successful new revision, edit, approval and rejection is linked through request/model-run IDs, `parent_action_id` and append-only audit events. Revision creation is serialized per ticket so numbers cannot collide. A human-edited revision inherits provenance via its parent; it does not invent a new LLM call. P7 migrations enforce immutable revision content/lineage for **all** revisions, status-only updates for authorized transitions, no deletion of historical revisions, and no update/delete after a revision reaches `rejected` or `approved` or a decision is recorded. No regeneration silently approves anything.

**Inputs:** ticket text, product ID, optional `mock_order_reference`; classify issue using deterministic taxonomy (`battery`, `connectivity`, `delivery`, `returns`, `other`) and track model/rule version. A mock order is a synthetic read-only row with `product_id`, `purchase_at`, `status`, `warranty_start/end` if present; absence or ambiguous match produces `unknown`, never an eligibility invention. Return eligibility is presented as *potentially covered* only when grounded policy+known order facts support it; support agent makes any real decision outside the system.

**Draft format:** empathetic factual acknowledgment; verified troubleshooting steps; cautious policy summary; next information requested; citations; issue classification; safety flags. Block unsupported claims, refund guarantees, invented order numbers and instructions to bypass human review. A human decision event stores `actor_id`, immutable `support_action_id` and revision, decision, rejection reason when applicable, `created_at`, retrieval_run_id and the exact approved final-text hash. Edits and regeneration have their own audit events; the original and every resulting revision remain inspectable. Audit old and new state; do not log unnecessary customer personal data.

**LangGraph evaluation:** deterministic Python state machine is selected. LangGraph is valuable if resumable branching with multiple tools/checkpoints becomes complex, but adds graph state serialization and another failure mode. RQ + PostgreSQL state + transactional approval is sufficient for MVP. Revisit only after a concrete missed requirement appears.

## 17. Database Schema and Persistence Design

**General contract:** PostgreSQL with UUID primary keys, `timestamptz` UTC values, schema-managed enums/checks, `created_at`, where relevant `updated_at`, and migration-owned indexes. `NOT NULL` for identities/state; `CHECK` on ratings, confidences and enum-like strings; FK `RESTRICT` for accountable history and `CASCADE` only for genuinely dependent replaceable indexes. Use transactions and typed SQLAlchemy models; nullable fields are intentional, not accidental. No physical hard deletion of referenced audit events. **Schema below is proposed**; no migration has been executed.

### 17.1 Essential entities and relationships

| Table (phase) | Purpose and key columns | PK / FK | Core constraints, indexes and relationships |
|---|---|---|---|
| `users` (P2) | Demo principals: `email`, `password_hash`, `role`, `is_active`, timestamps | `id` PK | Unique lowercased email; role in `admin/analyst/support`; email index; no self-registration |
| `products` (P2) | Catalog: `external_product_id`, `name`, `category`, `description`, timestamps | `id` PK | Unique external ID, nonempty name; btree category; referenced by reviews/docs/tickets/orders |
| `ingestion_jobs` (P3) | Shared upload/reprocess/evaluation job lifecycle: `kind`, `source_system`, `state`, `parent_job_id`, `file_hash?`, `job_variant`, `storage_key?`, ingestion counters, `attempt`, `lease_until`, timestamps, `requested_by` | `id` PK; FKs to `users`, optional self-parent | State/check counters ≥0; unique `(kind,source_system,file_hash,job_variant)` for repeat-upload dedupe; index `(state,created_at)`; job lineage. Evaluation jobs have `kind=evaluation`, `source_system=internal`, `file_hash=NULL`, zero/nonapplicable ingestion counters and no `ingestion_job_records`; evaluation case counts live in `evaluation_runs` |
| `ingestion_job_records` (P3) | Row outcomes: `job_id`, `row_number`, `source_id`, `outcome`, `error_code`, `record_id` | `id` PK; FK to job | Unique `(job_id,row_number)`; outcome `accepted/rejected/duplicate/conflict`; job/outcome index |
| `reviews` (P3) | Immutable source: `source_system`, `external_review_id`, `product_id`, `raw_text`, `rating`, `reviewed_at`, `ingestion_job_id`, `raw_hash`, `created_at` | `id` PK; FKs product/job | Unique `(source_system,external_review_id)`; rating 1–5; product/reviewed_at index; text preserved |
| `model_runs` (P2) | Execution lineage: `run_granularity` (`batch` for NLP/embedding batches; `llm_call` for **each provider invocation/attempt**), `task`, `request_id`, `job_id?` (nullable in P2, FK added in P3), `retry_of_model_run_id?`, `provider?` (actual runtime/provider when applicable, required for `llm_call`), `model_name`, `model_version` (actual revision or digest when known), `pipeline_version` (logical configuration/contract identity), `artifact_hash?`, `dataset_hash?`, `prompt_version?`, `prompt_hash?`, `input_tokens?`, `output_tokens?`, `latency_ms?`, `status`, `error_code?`, `error_detail_redacted?`, timestamps | `id` PK; optional self-FK for retry; `job_id` FK to `ingestion_jobs` only after P3 migration | CHECK valid granularity/status; `llm_call` requires provider, model and prompt version/hash, one row per attempt including failures; nullable tokens mean unreported (never invented); index request/job, task/model/version, time |
| `review_predictions` (P4C) | Overall result: `review_id`, `pipeline_version`, `result_version`, `bilstm_model_run_id`, `native_label`, `model_score`, `resolved_label`, `absa_model_run_id?`, `processed_at` | `id` PK; FKs review and contributing model runs | Unique `(review_id,pipeline_version,result_version)`; native label binary; resolved label positive/negative/mixed; raw sigmoid 0–1 is uncalibrated; unavailable result tracked by status, with no fabricated label |
| `review_aspects` (P4C) | `review_id`, `model_run_id`, `pipeline_version`, `result_version`, `aspect_key`, `sentiment`, optional `category_key` and `mapping_version` | `id` PK; FKs review and model run | Unique `(review_id,pipeline_version,result_version,aspect_key)`; bounded nonempty open keys, category metadata optional and versioned; aspect sentiment positive/negative/neutral/mixed |
| `review_aspect_evidence` (P4C) | One row per evidence item: `review_aspect_id`, `ordinal`, `raw_mention`, `evidence_text`, `span_start?`, `span_end?`, `polarity`, `model_run_id` | `id` PK; FKs aspect and actual producing run | Unique `(review_aspect_id,ordinal)`; evidence polarity positive/negative/neutral; paired half-open offsets validated against the original text, null only if no verified span exists |
| `review_summaries` (P4C) | `review_id`, `pipeline_version`, `result_version`, `summary_text`, `model_run_id`, `fallback_reason?`, `created_at` | `id` PK; FKs review and actual generating run | Unique `(review_id,pipeline_version,result_version)`; bounded nonempty text and immutable history; failed attempts stay in job/run records |
| `review_search_index` (P6) | Derived review retrieval: `review_id`, `embedding`, `fts`, `embedding_model_version`, `indexed_at` | `review_id` PK/FK reviews | vector(384), GIN on FTS, HNSW vector index if feasible, version filter; rebuildable without changing source |
| `documents` (P5) | Document versions: `logical_document_key`, `ingestion_job_id?`, `product_id`, `category`, `filename`, `storage_key`, `sha256`, `version`, `is_approved`, `status`, `effective_at?`, `expires_at?`, `page_count`, `uploaded_by`, `created_at`, `retired_at` | `id` PK; FKs P3 ingestion job, product nullable, user | Category allowlist, unique `(logical_document_key,version)`, SHA index, status checks, `expires_at > effective_at` when both set; scoped retrieval of active, approved and time-applicable versions |
| `document_chunks` (P5) | Citation units: `document_id`, `chunk_index`, `page_start`, `page_end`, `content`, `embedding`, `fts`, `embedding_model_version`, `chunker_version`, `created_at` | `id` PK; FK document | Unique `(document_id,chunk_index)`; page consistency, nonempty content, vector(384), GIN FTS, HNSW vector; immutable to preserve citations |
| `retrieval_runs` (P5, extended in P6) | `request_id`, retriever/config version, scope/filters, status, timestamp and bounded ordered hit records with source ID/version, chunk/page where applicable, path ranks/scores and context selection | `id` PK | Persist before returning the run ID, including empty results; validate typed source references against authorized immutable records. P5 stores document runs; P6 adds review runs. Reuse the run for answer/draft citation validation |
| `support_tickets` (P3/P7) | Raw ticket + workflow: `source_system`, `external_ticket_id?`, `api_idempotency_key?`, `product_id`, `raw_text`, `mock_order_id?`, `issue_category`, `status`, `version`, `created_by`, timestamps | `id` PK; FKs product/user; `mock_order_id` FK added in P7 after `mock_orders` exists | Unique `(source_system,external_ticket_id)` when nonnull and `(source_system,created_by,api_idempotency_key)` when nonnull; status check; ticket/product/time indexes; optimistic version |
| `mock_orders` (P7) | Synthetic read-only order facts: `reference`, `product_id`, `purchased_at`, `status`, `warranty_end_at` | `id` PK; FK product | Unique reference; immutable via application and DB limited grant; no real customer/order integration |
| `support_actions` (P7) | Draft/revision history: `ticket_id`, `revision`, `parent_action_id?`, `draft_text`, `status`, `citations_json`, `retrieval_run_id`, `model_run_id` (successful `llm_call` when generated), `edited_by`, `created_at` | `id` PK; FKs ticket, retrieval_run, model_run nullable, user nullable; composite self-FK `(ticket_id,parent_action_id)` keeps parent within ticket | Unique `(ticket_id,revision)` and supporting `(ticket_id,id)`; per-ticket revision increases monotonically; statuses `draft/awaiting_approval/superseded/approved/rejected`; partial unique index allows at most one `awaiting_approval` revision per ticket; draft content/lineage never change after insert; only allowed status transitions may update status, and historical rows cannot be deleted (P7 DB immutability trigger); terminal `approved/rejected` rows cannot be updated at all; failed calls trace by request ID |
| `approvals` (P7) | Immutable human decisions: `ticket_id`, `support_action_id`, `actor_id`, `decision`, `reason`, `final_text_hash`, `created_at` | `id` PK; FKs user and composite `(ticket_id,support_action_id)` to the same-ticket action | Decision `approved/rejected`; unique `(support_action_id)` final decision, nonnull human actor, nonempty reason for rejection and final-text hash for approval; P7 DB immutability trigger forbids update/delete of decisions; index actor/time |
| `audit_events` (P2/P7) | Append-only state transition log: `actor_id`, `event_type`, `entity_type`, `entity_id`, `request_id`, `previous_state`, `next_state`, `metadata_json`, `occurred_at` | `id` PK; FK actor nullable for worker events | Append-only app permission; index entity+time/request; sanitize metadata/PII |
| `evaluation_runs` (P8) | Persisted queued evaluation history: `job_id` (required), `suite_name`, `dataset_hash`, `config_hash`, `model_version`, `metrics_json?`, `case_count?`, `status`, `artifact_key?`, timestamps | `id` PK; `job_id NOT NULL UNIQUE` FK to P3 `ingestion_jobs` (`kind=evaluation` verified before linking) | State mirrors authoritative job lifecycle; metrics/case counts are populated from executed evaluation only, never ingestion counters. Partial unique index on active `(suite_name,dataset_hash,config_hash,model_version)` prevents duplicate active runs; suite/time index. No synchronous persisted evaluation mode in MVP; Phase 4 standalone CLI evaluation writes artifacts without an `evaluation_runs` row |

**Deferred tables:** `prompt_versions` (use versioned prompts in Git and reference commit/hash in `model_runs`; add DB table only if runtime editing is needed); `evaluation_cases` (frozen versioned JSONL fixture first; DB table only for UI case-level editing); `feedback_events` (later feedback collection/labeling workflow). A separate `support_actions` table is justified because review/edit history must survive final approval. **Optional** `job_attempts` if retry observability outgrows audit event metadata. Avoid extra entities for their own sake.

**Schema checks to prove in the owning phase:** nullable composite uniqueness semantics; paired evidence offsets and source-text consistency; `support_tickets.mock_order_id` FK added in P7 only after `mock_orders` creation; check unique `(kind,source_system,file_hash,job_variant)` permits distinct source namespaces and explicit reprocess; analyze `document_chunks` vector index eligibility; ensure no conflicting cascade from immutable history. **Granularity is decided now:** `model_runs.run_granularity` is an explicit constrained column, not free-form metadata. A single row represents a non-LLM **batch execution** or exactly one **LLM provider call attempt**; retries create distinct linked rows. No separate `llm_calls` table is needed.

### 17.2 Proposed ER diagram

```mermaid
erDiagram
  USERS ||--o{ INGESTION_JOBS : requests
  USERS ||--o{ DOCUMENTS : uploads
  USERS ||--o{ SUPPORT_TICKETS : creates
  USERS ||--o{ APPROVALS : decides
  PRODUCTS ||--o{ REVIEWS : receives
  PRODUCTS ||--o{ DOCUMENTS : scoped_to
  PRODUCTS ||--o{ SUPPORT_TICKETS : concerns
  PRODUCTS ||--o{ MOCK_ORDERS : belongs_to
  INGESTION_JOBS ||--o{ INGESTION_JOB_RECORDS : tracks
  INGESTION_JOBS |o--o{ MODEL_RUNS : traces_after_P3
  INGESTION_JOBS ||--o| EVALUATION_RUNS : executes_P8
  INGESTION_JOBS ||--o{ REVIEWS : imports
  REVIEWS ||--o{ REVIEW_PREDICTIONS : analyzed_by
  MODEL_RUNS ||--o{ REVIEW_PREDICTIONS : produces
  REVIEWS ||--o{ REVIEW_ASPECTS : analyzed_by
  REVIEW_ASPECTS ||--o{ REVIEW_ASPECT_EVIDENCE : supports
  REVIEWS ||--o{ REVIEW_SUMMARIES : summarized_by
  RETRIEVAL_RUNS ||--o{ SUPPORT_ACTIONS : grounds
  REVIEWS ||--o| REVIEW_SEARCH_INDEX : indexed_as
  DOCUMENTS ||--o{ DOCUMENT_CHUNKS : splits_into
  MOCK_ORDERS |o--o{ SUPPORT_TICKETS : references
  SUPPORT_TICKETS ||--o{ SUPPORT_ACTIONS : has
  SUPPORT_ACTIONS |o--o{ SUPPORT_ACTIONS : revises
  MODEL_RUNS |o--o{ SUPPORT_ACTIONS : generates
  SUPPORT_ACTIONS ||--o| APPROVALS : decided_by
  USERS |o--o{ AUDIT_EVENTS : initiates
```

### 17.3 Vector, full-text and migration strategy

- `document_chunks.embedding` and `review_search_index.embedding` use the **same pinned model/dimension** initially, but independent vectors and indexes so source filtering is unambiguous. Both have GIN-indexed English `tsvector` for lexical search. PostgreSQL is authoritative for source text, annotation lineage, and retrieval citations; Redis holds no business truth.
- Preserve both version information and query-time filtering; changing embedding dimensions requires additive columns/tables or a new index namespace, re-embedding, validation and atomic active-version switch. Do not overwrite indexed chunks before validation.
- **Migration ordering:** P2 creates `model_runs.job_id UUID NULL` **without** an FK to the not-yet-created `ingestion_jobs`. P3 first creates `ingestion_jobs` and then adds the `model_runs.job_id → ingestion_jobs.id` FK (nullable, preserving existing P2 rows). P3 creates `support_tickets.mock_order_id UUID NULL` without its FK; P7 creates `mock_orders` first and then adds that FK. P8 creates `evaluation_runs` with its required `job_id` FK only after the P3 ledger exists; linking must validate `ingestion_jobs.kind=evaluation`. Test incremental P1→P2→P3→P7→P8 migrations against a clean database and P2-only/P3-only upgrade states; never reference a table before creation.
- Create forward-only Alembic revisions with tested downgrade where safe, seed catalog/demo data separately, never drop business tables in regular deploy. Index migrations consider lock/volume; document backups before risky changes. CI applies migrations to clean DB and tests schema constraints. Use SQL query plans to justify HNSW and GIN indexes; for tiny demo data, exact scan may outperform ANN and is acceptable.
- Retention proposal: demo uploads and derived data removable only by an admin-approved cleanup operation; keep audit metadata and tombstone source references when required; log access without raw ticket bodies; document model artifact/license provenance; no actual personal customer data should be required. Production legal retention schedules are outside scope.

## 18. REST API Design

**Namespace:** `/api/v1`. All request/response bodies typed Pydantic objects; timestamps ISO-8601 UTC; `id` UUID; pagination uses `limit` (1–100) and opaque cursor or offset with stable sort; all mutation responses include `request_id`; documentation via generated OpenAPI. `401` no/expired auth, `403` insufficient role, `422` invalid body, `413` oversized file, `409` conflicts, `429` rate limit, `503` dependencies down; `500` sanitized internal failures. Never echo stack traces or secrets to clients.

**Roles:** `Public`, `U` any authenticated user, `AN` analyst/admin, `SP` support/admin, `AD` admin only. Analyst read access to aggregate reviews, support agents to permitted tickets; no tenant isolation is claimed. Request/response schema names below are normative definitions to implement, not existing classes.

| Method + route | Role | Purpose — request → response | Validation and relevant errors |
|---|---|---|---|
| `GET /health/live` | Public | Process status → `Health{status,version}` | 200; no DB dependency |
| `GET /health/ready` | Public/local | DB/Redis readiness → `Health{status,dependencies}` | 503 on failure, no credentials in body |
| `POST /auth/login` | Public | `Login{email,password}` → `Token{access_token,expires_in,token_type}` | 401 bad login; throttle; never log password |
| `GET /auth/me` | U | Token → `UserView{id,email,role}` | 401 expired, 403 disabled |
| `GET /products` | U | `ProductFilter{cursor?,limit?}` → `Page<Product>` | 422 limit |
| `POST /products` | AD | `ProductCreate{external_product_id,name,category?}` → `Product` | 409 duplicate ID, 422 invalid name |
| `PATCH /products/{id}` | AD | `ProductPatch{name?,category?,description?}` → `Product` | 404 missing, 409 external ID conflict |
| `POST /ingestions/reviews` | AN | multipart `file,source_system,idempotency_key?` → `AcceptedJob{job_id,state}` | 202 accepted, 413 size, 415 format, 422 columns, 409 conflicting key |
| `POST /ingestions/tickets` | SP | multipart `file,source_system,idempotency_key?` → `AcceptedJob` | Same intake errors; tickets remain source records |
| `GET /jobs` | AD | `JobFilter{state?,kind?,cursor?,limit?}` → `Page<JobView>` | 422 invalid filter/limit; ordered newest first; sanitized failures only |
| `GET /jobs/{id}` | U (owner/AD) | Path ID → `JobView{kind,state,counts?,attempts,error_summary}` (ingestion counts absent for `kind=evaluation`) | 404 unauthorized/not found |
| `GET /jobs/{id}/records` | U (owner/AD) | `outcome?,cursor?` → `Page<JobRecord>` | 422 unknown outcome |
| `POST /jobs/{id}/retry` | AD | `RetryJob{mode:failed_only\|reprocess,pipeline_version?}` → `AcceptedJob`; for `kind=evaluation`, `failed_only` retries the whole failed evaluation suite, not import rows, and `reprocess` is invalid | 409 running/not eligible, 422 mode, 404 |
| `POST /reviews/{id}/enrich` | AN | `EnrichRequest{pipeline_version,force_new_version?}` → `AcceptedJob`; includes configured summary generation | 409 duplicate active request, 404 review; reuse matching completed version unless explicit reprocessing |
| `GET /reviews` | AN | `ReviewFilter{product_id?,sentiment?,date_from?,date_to?,pipeline_version?,cursor?}` → `Page<ReviewView>`; `ReviewView` exposes the selected stored summary (text, pipeline/result version, actual model-run provenance) or null and enrichment status; no inference on read | 422 bad ranges, unknown filter |
| `GET /analytics/overview` | AN | `AnalyticsFilter{product_id?,from?,to?,pipeline_version?}` → `Overview{counts,avg_rating,distribution,denominators}` | 422 bad filters, 409 unavailable pipeline version |
| `GET /analytics/aspects` | AN | `AnalyticsFilter` + `aspect?,category?,mapping_version?,limit?` → `AspectStats{rows,totals}`. `aspect` is an open normalized key. A category requires a mapping version. An unseen valid key returns an empty result | 422 malformed key, invalid mapping/filter combination or excessive limit |
| `GET /analytics/trends` | AN | `AnalyticsFilter` + `bucket:day\|month` → `TrendSeries{points,timezone}` | 422 unsupported bucket/range |
| `GET /analytics/compare` | AN | `product_ids=two IDs,aspects?` → `ProductComparison` | 422 !=2 products, 404 unknown product |
| `POST /intelligence/ask` | AN | `IntelligenceQuestion{question,product_ids?,from?,to?}` → `IntelligenceAnswer{intent,sql_metrics?:immutable typed SQL payload,text?:qualitative explanation,citations?,retrieval_run_id?,status}` | 422 unsupported filters, 424 unavailable LLM for qualitative |
| `POST /documents` | AD | multipart `file,category,product_id?,effective_at?,expires_at?,logical_document_key` → `AcceptedDocument{id,job_id,status}` | 413/415 file, 422 category, 409 conflicting version |
| `GET /documents` | U | `DocumentFilter{product_id?,category?,status?,cursor?}` → `Page<DocumentView>` | 422 filters; hide unauthorized docs |
| `GET /documents/{id}` | U | Document ID → `DocumentView{versions,status,metadata}` | 404 inaccessible |
| `POST /documents/{id}/approve` | AD | `DocumentApproval{approved:boolean}` → `DocumentView` | 409 not `ready`, missing version |
| `POST /retrieval/search` | AN or SP | `RetrievalQuery{query,product_id?,scope:review\|document,top_k?}` → `SearchHits{retrieval_run_id,hits:[citation_id,excerpt,retrieval_paths,ranks,per_path_scores?]}` | 422 bad top_k/scope, enforce doc approval |
| `POST /knowledge/ask` | U | `KnowledgeQuestion{question,product_id?,category?}` → `GroundedAnswer` | `insufficient_evidence` 200 typed abstention, 424 provider failure |
| `POST /tickets` | SP | `TicketCreate{product_id,ticket_text,mock_order_reference?,external_ticket_id?}` with `Idempotency-Key` header required when external ID is absent (server sets `source_system=api`) → `TicketView` | 422 empty text/missing required key, 404 product, 409 conflicting source ID or key; exact replay returns original ticket |
| `GET /tickets` | SP | `TicketFilter{status?,product_id?,cursor?}` → `Page<TicketView>` | 422 status/limit |
| `GET /tickets/{id}` | SP | Ticket ID → `TicketView{actions,decisions,redacted_event_history}` | 404; access scoped |
| `POST /tickets/{id}/classify` | SP | `ClassifyTicket{}` → `TicketView{category,version}` | 409 invalid state, 424 model issue |
| `POST /tickets/{id}/drafts` | SP | `DraftRequest{ticket_version,context?}` → `SupportDraft{action_id,revision,parent_action_id?,text,citations,status}`; first draft or separate regenerated revision after rejection, parent linked automatically | 409 stale/approved ticket or existing active draft; 422 context; 424 insufficient/provider failure; rejected predecessor remains unchanged |
| `PATCH /tickets/{id}/drafts/{action_id}` | SP | `DraftEdit{expected_revision,text}` → `SupportDraft` (new child revision; prior undecided row becomes `superseded` atomically) | 409 stale, noncurrent or decided action; 422 text; both revisions audited |
| `POST /tickets/{id}/drafts/{action_id}/decision` | SP | `Decision{expected_revision,decision:approve\|reject,reason?}` → `ApprovalView{decision,actor_id,at}`; only the current awaiting revision can transition to terminal `approved/rejected` | 409 stale, superseded or already decided; 422 missing rejection reason; approve finalizes internally, never sends |
| `GET /audit/events` | AD | `AuditFilter{entity_type?,entity_id?,cursor?}` → `Page<AuditEvent>` | 422 filter; redact PII |
| `POST /evaluations/runs` | AD | `EvaluationRequest{suite_id,config_version}` → `AcceptedJob{job_id,state,evaluation_run_id}`; always 202 for a persisted `kind=evaluation` shared-ledger job linked to that run (no synchronous API mode) | 404 suite, 409 duplicate active run |
| `GET /evaluations/runs` | AD | `cursor?,suite_id?` → `Page<EvaluationSummary>` | 422 limit |
| `GET /evaluations/runs/{id}` | AD | Run ID → `EvaluationResult{job_id,metrics?,dataset_hash,config_hash,status}`; `job_id` resolves through `/jobs/{id}` with `kind=evaluation` | 404 or pending typed state |

**Cross-cutting schema details:** Numeric values in `Overview`, `AspectStats`, `TrendSeries`, `ProductComparison` and `IntelligenceAnswer.sql_metrics` are populated only by the analytics service and displayed from their typed fields, never parsed from LLM prose. `Error{code,message,request_id,details?}`; `Page<T>{items,next_cursor,total?}`; `AcceptedJob` uses 202 and `Location` header; `GroundedAnswer` follows Section 14.3; `SupportDraft` returns only citation IDs validated against persisted chunks and sanitized excerpts. The decision endpoint is idempotent for exact repeated actor/decision/idempotency key and the same already-decided action, but rejects conflicting repeat decisions; an idempotent replay never creates another approval or revision. `GET /tickets/{id}` exposes chronological revisions, `parent_action_id`, immutable rejection/approval decisions and audit references. Rejecting preserves that action as `rejected`; a subsequent `POST /tickets/{id}/drafts` creates a separately linked revision. The sole internal finalization operation is human approval of the current revision, not delivery. **Status flags describe the true result**; no `200 success` if RQ enqueue or database transaction failed. OpenAPI tests check every published route and error type.

**Endpoint minimization note:** no arbitrary `POST /run_python`, no raw SQL route, no direct refund endpoint, no unsupervised “agent execute” endpoint, and no external message-delivery endpoint. Model tuning and review reprocessing are explicit operations, not hidden query parameters.

## 19. Security and Reliability

| Area | Required MVP control | Future hardening |
|---|---|---|
| Secrets | `.env` ignored, separate `.env.example`, backend-only provider keys, scrub logs | AWS Secrets Manager/rotation |
| Identity | Seeded local demo users, Argon2 password hash, short-lived JWT, disabled-account handling | OIDC, refresh/revocation, MFA |
| Authorization | Central RBAC; row-level filtering where needed; admin-only approval of document versions | Multi-tenant RBAC/row-level security |
| Uploads | MIME+signature allowlist, size/rows/pages cap, path-safe random storage keys, no macro execution | Malware scanning and content-disarm |
| SQL | Parameter binding, no arbitrary LLM-generated SQL, statement timeout | Separate read replica + readonly role |
| Prompt injection | Sources treated as data, no LLM tools, schema/grounding validation, injection test cases | Formal red-team and policy evaluator |
| Outputs | Pydantic/JSON validation, citation resolution, unsupported claim abstention | Learned factuality classifier + adjudication |
| API | Body limit, pagination, rate limiting on login/generation, CORS allowlist | WAF and per-customer quotas |
| Provider reliability | Network timeout, bounded retry with jitter, circuit-open response, idempotency | Regional failover |
| Job safety | Leases, retry limit, DLQ-like failed state, transaction boundaries, recovery scans | Formal outbox / monitoring alerts |
| Data safety | Synthetic orders, no PII needed, private storage, limited logging | Deletion workflows, encryption/KMS, DLP |
| Audit | Append-only application permission, actor timestamps, hashes for final text | External immutable audit sink |
| Backup | Named Compose volumes, documented backup/restore drill | Automated encrypted S3 snapshots |

**Threat boundaries:** browser is untrusted; imported CSV/PDF and user tickets are untrusted; retrieved chunks are untrusted; LLM outputs are untrusted; only application services may transition approved states. Local Docker ports for PostgreSQL and Redis are bound to loopback or private Docker network, never public. Add timeouts and max retries on provider/network IO; redact access tokens, raw order references and any sample PII. Store only data with documented permission to use.

## 20. LLMOps and AI Evaluation

### 20.1 Reproducible evaluation datasets

Keep frozen, de-identified, provenance-documented fixtures in `datasets/evaluation/` with SHA-256, annotation guideline, expected label/answer, source license or synthetic declaration, and no overlap with training/threshold-tuning sets. For sentiment, maintain distinct **training**, **validation** and **untouched human-labelled test** partitions; document exact/near-duplicate clustering and group/time leakage controls, use validation only for model/threshold selection, and reserve the human-labelled test solely for final reporting. Label provenance must distinguish human annotation from rating-derived weak supervision, with separate metrics and actual class supports for each evaluation source. Use stratified challenging cases: positive/negative/neutral, multi-aspect contrast, no-aspect, source contradictions, missing policy, irrelevant product docs, injection instructions, difficult citations and ambiguous numerical requests. Cover retrieval with relevance judgments, grounded RAG with supported/unsupported cases, support transitions and exact SQL metric/denominator fixtures. **Record actual dataset sizes and partitions when known; prescribe no split percentages or unverified case counts.** If legal/labeled data are unavailable, begin with clearly labeled synthetic cases and report their limits; never represent synthetic or rating-derived labels as human test annotations.

| Evaluation layer | Metrics | Ground truth and pass criterion |
|---|---|---|
| Overall sentiment | Per-class precision/recall/F1, macro F1, negative recall, confusion matrix, latency where evidence permits | Use an authorized, untouched labelled test for quality claims. Report unavailable historical data and unreproduced metrics as limitations. Verify the P4B preprocessing and resolver contract separately |
| ABSA | Aspect and sentiment accuracy, evidence-span validity, offsets and provenance | Independent human annotations from original review text where available; otherwise evaluation pending with a published rubric. Existing predictions and provisional regression results are not ground truth |
| Review summarization | Factuality, coverage, length/schema compliance and execution provenance | Frozen source reviews and checked outputs. Verify failures and fallback lineage separately |
| Retrieval | Recall@5, MRR@10, metadata filter accuracy | Relevance judgments per query; no cross-product leakage (0 filter violations) |
| RAG | Citation correctness, supported-answer rate, abstention precision/recall, relevance, human faithfulness rubric | 100% resolvable citations; **0 invented source IDs**; all unsupported fixture cases must abstain in CI gate |
| Analytics | Aggregate/percentage/denominator accuracy and typed direct-render fidelity | Exact SQL fixture expectations; **100%** match on deterministic cases; LLM prose cannot supply or modify displayed metrics |
| Support | Approval bypass count, policy citation correctness, rejection/edit/regeneration audit, unsafe-claim cases | **0 unauthorized transitions**; rejected revisions and decisions remain immutable; a new linked revision is permitted after rejection; no autonomous actions; every approval has actor and source draft |
| Operations | p50/p95 latency, tokens, estimated cost, fail/retry count, queue wait | Report observed values with environment; budget guard when configured |

**Metrics vs gates:** classification F1 thresholds should be set after baseline measurement; do **not** invent 90% claims. Gate deterministic invariants absolutely; treat semantic metrics as measured benchmarks with review and documented tradeoffs. For subjective quality, store multiple human adjudications and note disagreement. A Ragas LLM judge may be added as *supplemental* evidence, not as unchallenged ground truth.

### 20.2 Model, prompt and trace versioning

**Execution granularity:** `model_runs` serves two explicit cases: one `batch` row per non-LLM NLP/embedding batch (linked to its review predictions/job), and one `llm_call` row **per individual outbound provider invocation, including each retry**. The LLM gateway must persist the call record with `request_id` (and `job_id` where applicable), provider, exact model/tag, Git prompt version/path and SHA-256 prompt hash, model/pipeline versions, attempt/retry link, start/end timestamps, status (`started/succeeded/failed/timeout`), latency, provider-reported input/output token counts where available, and sanitized error code/details on failure. Missing provider usage is `NULL`/unavailable, not zero or invented. A completed generated draft references its successful LLM-call `model_run_id`; failed/retried call rows remain discoverable by request ID. No separate `llm_calls` table. Additional model/retriever configuration (temperature, token cap, embedding version, `top_k`, code commit, dataset hash, schema version) is recorded in bounded structured run metadata or linked evaluation config. Prompt files are versioned in Git; changes require regression evaluation. Keep full raw prompts/responses out of ordinary logs by default—store hashes and sanitized test traces; raw trace storage only with explicit permission and retention policy. If optional Langfuse enabled, redact metadata and verify its own access controls. One configured provider per call; fallback must create another individually traceable call, never silently switch models.

**Regression policy:** deterministic tests run every change; golden SQL/citation/filter cases must remain exact. If model or embedding version changes, run frozen evaluation suite, compare metrics and costs, review regressions and record approval before switching active model. Evaluation jobs persist actual results and failure reasons; never persist fabricated metrics. Experiment comparisons must identify same dataset hash and configuration differences.

## 21. Observability

**Logging baseline:** JSON records with `timestamp_utc`, `level`, `service`, `request_id`, `job_id?`, `entity_id?`, `model_run_id?`, `event`, `duration_ms?`, `error_code?`; never include secrets or full raw customer text. Request ID propagates browser→Streamlit→FastAPI→queue→worker (Streamlit forwards the correlation ID in its HTTP client); job IDs link to trace and row errors. Every LLM provider invocation has a unique `model_runs` row with provider/model, prompt version/hash, status, latency, nullable measured token counts and redacted failure details; retries have separate linked records. JSON log `model_run_id` resolves to that persisted call. Every failed provider call includes sanitized cause and retry disposition.

**Operational signals:** API request count by route/status, p95 route latency, queue depth, oldest queued age, worker retries/failures, document parse failures, RAG abstention count, invalid citations blocked, LLM calls and provider-reported tokens/estimated cost only when usage data are available, DB/Redis readiness and model-load failure. Begin with logs+DB reports and an authenticated basic monitoring UI; add Prometheus exporter and Grafana only if setup is warranted and measured. Alert policy and SLOs are future work; demonstrate a real injected failure and its trace.

## 22. Testing Strategy

| Layer | Tools / isolation | Must cover |
|---|---|---|
| Unit | Pytest; pure service tests/mocked adapters | Normalization, dedupe key, polarity labels, aspect parsing, intent routing, policy checks, baseline vector/lexical union, citation validator, state transitions; RRF only if the optional enhancement is enabled |
| API | FastAPI TestClient/HTTPX, auth fixtures | Success/error schemas, RBAC, 409 conflicts, validation, pagination |
| Database | Disposable test Postgres/pgvector with Alembic migrations | FK, uniqueness, same-ticket revision parent, one active awaiting draft, immutable rejected history/decisions, transactions, concurrent approval, vector version mismatch; P8 evaluation `job_id` NOT NULL/UNIQUE FK and wrong-kind job-link rejection |
| Worker integration | Disposable Redis/RQ + Postgres; fake model | Retry/lease/recovery, partial failure, idempotency, file retention; queued evaluation job state and retry without creating ingest row records or fabricated import counts |
| NLP eval | Frozen/versioned fixtures; independent ABSA labels where available; otherwise rubric and pending status | Train/validation/test separation, exact/near-duplicate leakage exclusion, weak-label provenance, validation-only threshold selection, baseline metrics, taxonomy, multi-aspect and lineage; never use model predictions as ground truth |
| Retrieval | Seeded tiny corpus and real pgvector/FTS integration | Required vector-only and lexical-only paths plus deterministic deduplicated union, product filters, citation resolution, injection handling, unsupported abstention; RRF/reranking benchmark only if adopted |
| LLM integration | Fake deterministic provider by default; opt-in live smoke test | Each provider call/retry gets its own `model_runs` trace with provider/model, prompt hash/version, provider-reported tokens (`NULL` if unavailable), locally measured latency, status/redacted error; valid/invalid response and fabricated citation blocker |
| E2E | Browser automation optional plus documented manual scripts | Review upload→analytics and document→ticket→edit→approve→audit, plus reject→separate linked draft→decision without rewriting rejection |
| Failure recovery | Fault injection | Worker kill, Redis unavailable, DB rollback, corrupt PDF, duplicate re-upload, provider offline |
| Deployment | Clean Docker Compose environment | Migrations, readiness, data persistence on restart, no secrets committed |

**CI gates:** formatting/lint, type checks for core modules, unit/API tests, ephemeral DB integration tests, migration check, dependency lock validation and a secret-scan baseline. ML model downloads and paid hosted calls are **opt-in**, not required on every PR; use fixed in-repo test fixtures. `TEST_REPORT.md` must include exact commands, environment, passed/failed/skipped counts and limitations. Windows CMD pytest invocations include an explicit `--basetemp` pointing to a dedicated disposable directory. Report actual process results.

**Manual acceptance examples:** malformed CSV reports the rejected row, duplicate file has no new reviews, second model version leaves source unchanged, sentiment test labels are human-annotated and disjoint from training/validation duplicate clusters, calculated negative percentage matches hand-computed SQL data and is rendered from typed fields even if the LLM is offline, each failed/retried provider call has a linked individual trace, cross-product policy never appears in retrieved context, fabricated citation rejected, stale draft update gets 409, rejected draft and decision stay immutable after new generation, edited revision supersedes but does not overwrite its parent, only the current awaiting draft can be approved, vector and FTS paths both return scoped citations, Docker restart retains persisted data.

## 23. Phase-Wise Engineering Roadmap

**Governance:** Phases are technical milestones, not duration estimates. No implementation agent may advance merely because code was written. Each phase uses the **25 fields** specified below. `P0` through `P10` designate phase labels, not release dates. The developer approves each gate after reviewing actual evidence.

### Phase 0 — Discovery, Existing NLP Audit and Architecture Finalization

1. **Objective:** Establish trustworthy project assumptions, legacy evidence, data provenance and signed architecture choices.
2. **Why it exists:** Reusing an opaque model or illegal dataset could invalidate all later quality claims.
3. **Value:** A defendable scope, safe reuse list and reproducible comparison baseline.
4. **Preconditions:** Attempt **read-only** access to the public legacy repository and relevant artifacts; access is not guaranteed. For inaccessible materials, record each affected finding as **PENDING** with the reason, continue Phase 0 using available evidence, and block only decisions that genuinely require the missing evidence. Never claim inaccessible source, model, dataset or training artifacts were inspected; keep the legacy repository untouched. Inventory the actual repository. It contains legacy Flask/Compose code and the finalized standalone ABSA component. The target FastAPI application foundation is still planned.
5. **Detailed scope:** Inspect legacy source, notebook, artifacts, requirements, model training pipeline, dataset references, labels, splits, DB and deployment; record the developer-resolved MVP NLP direction below while retaining evidence gaps as pending.
6. **Functional requirements:** None built; map FR-01–FR-18 into a verifiable requirement traceability matrix.
7. **Technical design:** FastAPI and local/Docker-first remain selected. AWS is deferred. The binary BiLSTM is retained for overall polarity. Qwen 3.5 2B is the untuned Ollama primary for ABSA and summarization. Canonical ABSA v6 is the sole traditional fallback. FLAN-T5-small remains a disabled future summarization fine-tuning candidate. ABSA uses positive/negative/neutral/mixed with internal unknown. Overall mixed is pipeline-derived from ABSA with its implementation threshold still undecided. Fine-tuning is deferred. Dataset subset, licensing and legacy performance evidence remain pending.
8. **Components:** Architect/developer own ADRs; audit harness is offline and isolated; no new API runtime.
9. **Modules:** Design only for ingestion, NLP, retrieval, analytics, support, audit and provider adapter.
10. **Files/directories:** `../ai/legacy_nlp_audit.md`, `../product/requirements.md`, `ARCHITECTURE_DECISIONS.md`, approved `BUILD_PLAN.md`. During Phase 0, create/initialize `PHASE_STATUS.md` and `AGENTS.md`, and record approved decisions in `ARCHITECTURE_DECISIONS.md`. Create `IMPLEMENTATION_PLAN.md` before the first authorized implementation phase and `TEST_REPORT.md` when recording its test gate. A missing file before its planned creation point is not an implementation defect.
11. **DB changes:** None; entity inventory and constraints reviewed on paper.
12. **API changes:** None; endpoint contract reviewed on paper.
13. **Internal dependencies:** NLP model direction and initial ABSA labels are resolved as stated above. Dataset provenance, licensing, label quality/sources, split integrity, duplicate leakage and BiLSTM reproduction remain pending evidence; other unresolved product-scope decisions remain subject to the assumptions table.
14. **External dependencies:** Read-only legacy GitHub content and relevant artifacts where accessible; source dataset license and pretrained model rights must be verified before reuse, or recorded **PENDING** with reuse blocked.
15. **Task sequence:** Inventory → license/provenance check → distinguish human/weak labels and training/validation/untouched test partitions → duplicate/near-duplicate leakage inspection → reproducibility test and performance measurement where possible → evidence-supported component disposition or **PENDING** reason → approve ADRs.
16. **Unit testing:** Test any audit-only label mapping or preprocessing reproduction with known examples; document not-run if no script required.
17. **Integration testing:** If model can be loaded safely, run fixed inputs through isolated legacy inference; do not connect production DB or alter legacy repo.
18. **Manual verification:** Developer inspects available provenance documents, reproduced confusion matrix (if feasible), dependency compatibility and proposed data samples; verifies **PENDING** findings identify inaccessible evidence and why it matters.
19. **Failure scenarios:** Missing model license, corrupted artifact, unpinned dependencies, unexplained 92% metric, possible label leakage.
20. **Acceptance criteria:** Every candidate component receives an evidence-supported reuse/refactor/rebuild/retire decision **or PENDING with access reason**; missing evidence is never represented as inspected. Dataset rights, split purpose/integrity, duplicate-cluster isolation and human-versus-rating-derived labels are documented or marked **PENDING**, and reuse depending on missing rights/evidence is blocked, not unrelated Phase 0 work; legacy performance labeled verified/not verified; architectural choices signed off. Record the unavailable exact BiLSTM training subset and the historical Phase 0 ABSA evaluation deferral. Phase 8 supersedes that deferral for evaluation planning; without independent labels, report accuracy as pending. Neither requires reconstructing the subset or conducting unrelated experimentation.
21. **Deliverables:** Audit report, accepted ADRs, requirement traceability matrix, risk register, approved plan.
22. **Known limitations:** Available public source does not prove model generalization; no production test or new feature delivered.
23. **Risks/mitigations:** Legacy weights may be incompatible or unsafe to load; keep affected artifact reuse gated and escalate any replacement or deferral.
24. **Completion checklist:** [ ] license decision or **PENDING** with reuse blocked [ ] train/validation/human-test split findings or **PENDING** reason [ ] near-duplicate leakage findings or **PENDING** reason [ ] weak-label provenance or **PENDING** reason [ ] candidate model results or “unverified” [ ] unavailable-artifact register [ ] ADR review [ ] scope lock.
25. **Developer approval gate:** Sign off the audit, traceability, accepted ADRs and documented limitations before P1. Approve data/model reuse and exact artifact revisions at the owning phase before affected use or distribution. P1 requires separate implementation approval and can use synthetic fixtures without loading legacy models.

### Phase 1 — Application Foundation and Development Infrastructure

1. **Objective:** Deliver a bootable typed API, worker and local development stack with observable health.
2. **Why:** Shared infrastructure and test conventions should precede data logic.
3. **Value:** Reproducible start, independent processes, reliable automated testing.
4. **Preconditions:** P0 design accepted and explicit P1 approval recorded in PHASE_STATUS.md. Review the existing workspace as the starting point.
5. **Detailed scope:** FastAPI app factory, Pydantic settings, structured logs, error envelope, dependency wiring, Compose Postgres/pgvector+Redis+API+RQ worker; frontend not implemented yet.
6. **Functional requirements:** Foundation for FR-17/FR-18; GET liveness/readiness.
7. **Technical design:** App startup validates config; health distinguishes DB/queue; task registration is bounded. Validate the CPU resource policy in §10 using one ML worker and persistent model caching. Verify cold startup using pre-staged artifacts with outbound access disabled. Transformers attempted a Hugging Face tokenizer metadata lookup despite local-files-only during ABSA validation. Document a reproducible offline dependency/cache configuration and verify it in P1 while preserving ABSA inference.
8. **Components:** API and worker separate services; PostgreSQL isolated in data tier; Redis not exposed publicly.
9. **Modules:** `core`, `db`, `infrastructure`, `workers`, `api/v1` and test fixtures.
10. **Files:** `backend/pyproject.toml`, `backend/app/main.py`, config/logging files, `compose.yaml`, Dockerfiles, `.env.example`, `AGENTS.md`, CI workflow, tests.
11. **DB changes:** PostgreSQL and pgvector extension availability only; no business tables yet.
12. **API changes:** `GET /health/live`, `GET /health/ready`, typed standard errors.
13. **Internal dependencies:** Agreed package layout and configuration names.
14. **External dependencies:** Docker/Compose, compatible Python image, PostgreSQL/pgvector and Redis image versions.
15. **Task sequence:** Pin versions → scaffold backend → wire configs/health/logging → Compose → worker → test harness → CI → docs.
16. **Unit tests:** Invalid settings, error envelope, request-ID propagation, secret redaction.
17. **Integration tests:** Compose readiness and API→DB/Redis connectivity; worker ping task and graceful shutdown.
18. **Manual verification:** Clean start, stop, restart; `GET /health/*`; inspect sanitized logs on missing Redis.
19. **Failure scenarios:** DB down, Redis down, bad env, unsupported Python/model dependency.
20. **Acceptance criteria:** One documented command starts all services; live health responds without DB; ready returns 503 if DB/Redis unavailable; CI runs tests; no committed secret; worker receives a dummy job.
21. **Deliverables:** Bootable infrastructure, CI checks, run instructions and test report.
22. **Limitations:** No auth/data ingest/ML/real UI yet.
23. **Risks/mitigations:** Windows/Linux path and image compatibility; favor Docker mounts and documented CMD equivalents.
24. **Checklist:** [ ] pinned deps [ ] Compose clean start [ ] readiness failure test [ ] worker smoke [ ] CI [ ] docs.
25. **Approval gate:** Developer runs clean-stack verification and explicitly approves P2.

### Phase 2 — Database Architecture and Backend Core

1. **Objective:** Persist users/products/audit foundation and enforce core service contracts.
2. **Why:** All later imports and approval history need stable IDs, constraints and authentication.
3. **Value:** Demonstrates robust API design, schema migrations and authorized access.
4. **Preconditions:** P1 infra, test DB and CI healthy.
5. **Scope:** SQLAlchemy/Alembic, DB sessions, users and products repositories, Argon2 demo login/JWT, RBAC, base audit writer.
6. **Functional requirements:** FR-01, FR-02, initial FR-15.
7. **Technical design:** Request-scoped DB transactions; role checks in dependencies and services; migrations under version control; audit rows appended transactionally.
8. **Components:** Auth→user repo, Catalog→product repo, Audit→event repo.
9. **Modules:** `auth`, `catalog`, `audit`, shared model-run persistence, `db`, `api/v1`.
10. **Files:** model/repository/service/router/schema files for selected modules; Alembic migration; test factories; seed script.
11. **DB changes:** `users`, `products`, `audit_events`, shared `model_runs` table with constrained `batch`/`llm_call` granularity, per-call provider/model/prompt hash/version, nullable provider-reported token usage, locally measured latency/status/error fields, indexes and valid P2 self/user FKs and checks. Create nullable `model_runs.job_id` **without an ingestion-job FK** until P3.
12. **API changes:** Login/me, products list/create/patch, auth errors.
13. **Internal dependencies:** P1 config/DB session/logging.
14. **External dependencies:** Argon2 and token-signing libs pinned; no hosted service.
15. **Tasks:** Write migration → implement repositories → service auth/catalog → router → audit hook → sample seeding → tests.
16. **Unit tests:** Password/role validation, JWT expiry, product validators, audit redaction.
17. **Integration tests:** Fresh DB migrate, uniqueness/index constraints, role access, transaction rollback/audit consistency; verify P2 migration creates nullable `model_runs.job_id` without referencing a nonexistent job table.
18. **Manual verification:** Seed admin/analyst/support, login, forbidden write from support, duplicate product 409.
19. **Failure scenarios:** Bad credentials, disabled user, duplicate identifier, migration failure, DB outage.
20. **Acceptance criteria:** Unauthorized product mutation always 403; invalid login 401; duplicate external product 409; migration repeatable on clean DB; audit records real actor and event; `model_runs` constrains batch versus individual LLM-call records and accepts safely redacted failure/unknown-token state.
21. **Deliverables:** Auth/catalog API, migration history, RBAC matrix, seed fixtures and verified tests.
22. **Limitations:** Local accounts are demo identity, not enterprise IAM.
23. **Risks/mitigations:** Auth scope creep; disable public sign-up and external SSO.
24. **Checklist:** [ ] migrations [ ] RBAC [ ] seeds [ ] constraints [ ] negative auth tests [ ] DB rollback tests.
25. **Approval gate:** Developer verifies roles, schema and tests before import implementation.

### Phase 3 — Customer Data Ingestion and Data Quality

1. **Objective:** Convert review/ticket CSVs into traceable, nonduplicated source records.
2. **Why:** Bad ingestion makes downstream analytics falsely precise.
3. **Value:** Measurable lineage, failure recovery and real data engineering expertise.
4. **Preconditions:** P2 catalog/auth and P1 worker/storage ready; legal or synthetic input available.
5. **Scope:** File upload validation, row schema, normalization, catalog binding, dedupe, job ledger, retry, source storage and ticket API intake data persistence.
6. **Functional requirements:** FR-03/04/05, job tracking subset FR-17.
7. **Technical design:** Save private upload + checksum; DB queued job → RQ worker; idempotent source-ID upsert; save row outcomes; lease/retry; original text immutable.
8. **Components:** Upload route→ingestion service→storage adapter→worker→review/ticket repositories.
9. **Modules:** `ingestion`, `catalog`, `support` (ticket source model only), `workers`, `audit`.
10. **Files:** ingestion schema/validator/processor/service/repositories/router, row fixtures, worker tests, pipeline docs.
11. **DB changes:** Create `ingestion_jobs` first, with source-scoped file dedupe `(kind,source_system,file_hash,job_variant)`, then add nullable FK from existing `model_runs.job_id`; create `ingestion_job_records`, `reviews`, base `support_tickets` and source/parent-job indexes; reserve `kind=evaluation` in the shared ledger for P8 without creating evaluation rows in P3. Base `support_tickets.mock_order_id` is nullable without FK until P7 creates `mock_orders`; enforce scoped external-ticket and API idempotency uniqueness.
12. **API changes:** Upload reviews/tickets, job status/row outcomes/retry, initial API ticket intake if needed for test.
13. **Internal dependencies:** Product identity, audit writer, DB transactions, queue and storage.
14. **External dependencies:** No new service; storage volume is required.
15. **Tasks:** Migrate job ledger then add model-run job FK → define sample schema → validate first → store hash/job → enqueue → normalize/resolve products → transactional row ingest → errors/counters → retry/recovery → integration tests; defer NLP inference until P4.
16. **Unit tests:** Missing columns, UTF-8 BOM, invalid ratings/date, whitespace, duplicate source ID, conflicting text, unknown product.
17. **Integration tests:** Real Postgres+Redis ingest, crash/retry, concurrent duplicate jobs, final row count equality, DB failure recovery; upgrade P2 schema to P3 with a valid `model_runs.job_id` FK and no FK to missing `mock_orders`; verify API ticket idempotency, source-scoped job/file dedupe and source-scoped ticket uniqueness.
18. **Manual verification:** Upload valid/mixed/invalid files; inspect job states; rerun same file; retry failed records.
19. **Failure scenarios:** Oversized/malformed CSV, partial bad rows, worker kill, lost enqueue, source conflict, storage disappearance.
20. **Acceptance criteria:** P2→P3 migration succeeds with `model_runs.job_id` FK added only after `ingestion_jobs` exists; P3 ingestion succeeds without P4; for seeded mixed sample, `parsed = accepted+rejected+duplicate+conflict`; repeated import produces 0 additional reviews; raw text exactly preserved; failures cite row/reason; recovery does not duplicate records.
21. **Deliverables:** Two source ingestion paths, job monitoring endpoints, sample fixture and lineage demo.
22. **Limitations:** CSV + API only; no live marketplace connectors or full text-language normalization guarantees.
23. **Risks/mitigations:** Text-only dedupe false positives; use source IDs and explicit conflict status.
24. **Checklist:** [ ] schema validation [ ] row ledger [ ] source uniqueness [ ] retry tests [ ] crash test [ ] sample demo.
25. **Approval gate:** Developer manually verifies count invariant and repeated-ingest behavior.

### Phase 4A — Standalone ABSA and Summarization Components

1. **Objective:** Implement and evaluate NLP components independently of database and queue integration.
2. **Preconditions:** Relevant Phase 0 NLP model/taxonomy decisions resolved; contracts documented; explicit developer approval for 4A.
3. **Not prerequisites:** Phase 3, database schemas, Redis/RQ, BiLSTM preprocessing resolution, or reconstruction of the deleted 700k subset.
4. **Scope:** Reuse finalized ABSA (Qwen primary, canonical v6 sole fallback). Remaining standalone work is the typed summarization contract in §13.4, including configurable lazy inference, output validation, explicit failure/fallback provenance and focused tests. No persistence, background jobs, BiLSTM changes, retraining/fine-tuning, AWS, or unrelated architecture.
5. **Runtime/test requirements:** No model downloads during imports or standard unit tests; Hugging Face cache via `HF_HOME`; mock model/provider interfaces in unit tests; model-heavy tests separately marked.
6. **Acceptance/gate:** Component tests and structured contracts reviewed; explicit developer approval before 4B or 4C.

### Phase 4B — BiLSTM Overall Sentiment and Mixed Resolver

1. **Objective:** Implement the binary overall-sentiment contract and pipeline-level positive/negative/mixed result.
2. **Preconditions:** Explicit developer approval. Start P4B by establishing trust and provenance of the `.keras`/tokenizer pair and resolving preprocessing compatibility, including length, tokenizer identity, normalization, padding/truncation and label mapping. Notebook inputs use about 320 tokens and legacy `app.py` uses 150. Verify and approve the contract before changing or integrating BiLSTM behavior. P4A is independent of this work.
3. **Scope:** Use existing BiLSTM only, native positive/negative labels, remove learned-neutral interpretation, call sigmoid output `model_score` unless calibrated, preserve prediction/ABSA/final-label provenance, and implement a deterministic evidence-balance resolver. No retraining/fine-tuning.
4. **Mixed policy:** Base label comes from BiLSTM; ABSA resolves to `mixed` only when both positive and negative polar evidence exist and `minority_evidence_share >= 0.35` (`evidence-balance-v1`, configurable MVP heuristic to be evaluated in P8), keeping 2:1 or stronger dominant reviews at their BiLSTM base polarity.
5. **Tests:** Positive/negative, boundaries, preprocessing consistency, tokenizer/model compatibility, deterministic inference, dominant polarity with minor opposition, balanced evidence, ABSA failure, no aspects, repeated aspects and conflicting evidence.
6. **Acceptance/gate:** Developer-accepted on 2026-11-29 (`backend/app/sentiment.py`, service injection wired); end-to-end route/workflow consumption and an approved backend TensorFlow runtime dependency strategy are explicit P4C prerequisites.

### Phase 4C — NLP Persistence and Application Integration

1. **Objective:** Integrate completed standalone NLP components into ReviewIQ data and job flows.
2. **Preconditions:** Phase 3 data-layer implemented and approved where required; Phase 4A completed and accepted for components entering integration. Phase 4B completed and accepted, or explicitly deferred by the developer with documented temporary behavior. Explicit developer approval for 4C.
3. **Scope:** Persist overall results, ABSA aspect and evidence rows, summaries and actual model runs (§§17–18), background-job orchestration, FastAPI service integration, fallback/status persistence, error handling and end-to-end flow. This is where Phase 3 dependencies apply.
4. **Acceptance/gate:** Verify versioned persistence, separate actual model lineage, multi-span evidence round trips, summary reads without regeneration, retry behavior and source immutability. Obtain developer approval before subsequent phases.

### Phase 5 — Knowledge Document Ingestion and Basic RAG

1. **Objective:** Ingest authorized documents and produce source-cited answers or abstentions.
2. **Why:** Support grounding requires reliable source parsing before fancy retrieval.
3. **Value:** End-to-end RAG with traceable citations and document lifecycle management.
4. **Preconditions:** P3 shared `ingestion_jobs` ledger/status/retry endpoints, P2 auth/catalog, P1 worker/storage, Postgres pgvector capability and configured embedding/LLM adapters; P4 sentiment modeling is not required.
5. **Scope:** PDF/DOCX/TXT validation/extraction, chunking, vector and PostgreSQL lexical indexing/retrieval, product/category metadata, document approval, deterministic deduplicated candidate union and grounded Q&A. Document jobs reuse P3 ledger with `source_system=document_upload` and a `job_variant` scoped to logical document/version.
6. **Functional requirements:** FR-09/10/11 (baseline RAG).
7. **Technical design:** Versioned document state, page-aware chunks, 384-D embeddings, filtered pgvector and FTS queries with baseline deduplicated union (no RRF required), typed LLM gateway, cite resolution and abstention validator.
8. **Components:** Document service→extractor→chunker→embedder→repository→retriever→LLM adapter→validator.
9. **Modules:** `retrieval`, `llm`, document ingestion worker, `audit`.
10. **Files:** Parser adapters, chunker, embedding client, retrieval service, prompt template, tests, sample licensed/synthetic policy files.
11. **DB changes:** `documents` (including optional P3 `ingestion_job_id` FK), `document_chunks`, vector/FTS fields and indexes, and `retrieval_runs` for persisted document evidence. P6 extends the same contract to reviews.
12. **API changes:** Upload/list/detail/approve documents, knowledge Q&A; status via job endpoints.
13. **Internal dependencies:** P3 persisted job ledger and status/retry contracts, catalog product scopes, worker, storage, P2 model-run records, auth; not P4.
14. **External dependencies:** Local embedding checkpoint and one configured LLM provider; live provider tests opt-in.
15. **Tasks:** Parse sample docs → validate metadata → chunk → embed/vector+FTS index → test independently scoped vector/lexical hits and deduplicated union → generate → validate citations → abstain → evaluate.
16. **Unit tests:** PDF/DOCX/TXT extraction boundaries, chunk/page metadata, prompt injection fixture, bogus citation rejection, empty context.
17. **Integration tests:** Real DB pgvector and PostgreSQL FTS retrieval, deterministic deduplicated union, P3 job-ledger-backed upload→ready status, wrong-product exclusion in both paths, expired/not-yet-effective/unapproved policy excluded, corrupted doc failure; one successful and one failed provider invocation each leave independently traceable `llm_call` records with provider-reported token usage if available (otherwise `NULL`) and locally measured latency.
18. **Manual verification:** Ask supported battery troubleshooting and unsupported refund eligibility questions; inspect each persisted cited chunk.
19. **Failure scenarios:** Scan-only PDF, malformed DOCX, model offline, dimension mismatch, no relevant policy, prompt injection in source.
20. **Acceptance criteria:** Both pgvector and FTS document retrieval return scoped, currently applicable and approved source chunks on seeded fixtures, and their baseline union deduplicates IDs; supported fixture cites actual page/chunk; unsupported fixture abstains; all citation IDs resolve; wrong-product policy never appears; re-upload creates version safely; failure appears as job status; each LLM call is individually traceable with provider/model, prompt version/hash, provider-reported usage when available (otherwise `NULL`), locally measured latency, status and sanitized errors. RRF/reranking are not required.
21. **Deliverables:** Working basic RAG vertical slice, provenance and evaluation samples.
22. **Limitations:** OCR and RRF/reranking not included in the baseline; English-first model.
23. **Risks/mitigations:** Retrieved but incorrect policy; require explicit approval and source-specific filter with citation validator.
24. **Checklist:** [ ] three formats [ ] chunk metadata [ ] vector index [ ] lexical index/query [ ] deduplicated union [ ] scope filter [ ] citation validator [ ] abstention tests.
25. **Approval gate:** Developer demonstrates both grounded answer and refusal with reference IDs.

### Phase 6 — Hybrid Retrieval and Customer Intelligence Analytics

1. **Objective:** Deliver correct SQL analytics, required vector+lexical review retrieval and SQL-plus-RAG customer intelligence; benchmark baseline retrieval.
2. **Why:** Numeric and qualitative questions demand different authoritative evidence.
3. **Value:** Demonstrates trustworthy AI analytics beyond a chatbot.
4. **Preconditions:** P3 source reviews, P4C versioned NLP, P5 retrieval infrastructure.
5. **Scope:** Review embeddings/FTS, independently usable vector and lexical queries with deterministic deduplicated union, analytics query templates, time/filter logic, question intent routing, product comparisons and baseline retrieval evaluation; RRF/reranking only after measured improvement.
6. **Functional requirements:** FR-07, FR-08 and richer FR-11.
7. **Technical design:** SQL-only numeric path; review RAG qualitative path; mixed path preserves immutable typed SQL results alongside cited review context; application renders numerical fields directly, with LLM limited to qualitative explanation; required pgvector + FTS queries use deterministic deduplicated union, and optional RRF/reranking requires demonstrated Recall@K/MRR improvement with acceptable latency.
8. **Components:** Intent router→analytics service and/or review retriever→answer assembler→typed SQL metric renderer and citation validator (not prose-number extraction).
9. **Modules:** `analytics`, `intelligence`, `retrieval`, `llm`, review search worker.
10. **Files:** Typed intent/filter schemas, aggregate repositories, metric dictionary, query router, review indexer, baseline vector/lexical union, evaluation fixtures/tests; optional fusion code only if justified.
11. **DB changes:** `review_search_index`, GIN/HNSW indexes where justified; analytics query indexes by product/date and active annotation version.
12. **API changes:** Analytics overview/aspects/trends/compare, review retrieval, `POST /intelligence/ask`.
13. **Internal dependencies:** Review/prediction model versions, document retriever, provider abstraction.
14. **External dependencies:** Sentence Transformers checkpoint already selected; no new database.
15. **Tasks:** Define metric denominators → implement SQL templates → fixture verification → index reviews → independently test pgvector and FTS retrieval → deterministic deduplicated union → intent routing → combined explanations → benchmark baseline; optionally experiment with RRF/reranking and enable only after measured, approved improvement.
16. **Unit tests:** Date filters, negative percentage denominator, zero data, distinct aspect-review counts, immutable typed metric serialization/direct rendering, intent validator, stable vector/lexical union and deduplication; RRF ties only if optional RRF is adopted.
17. **Integration tests:** DB exact aggregate matches, negative-review filters, cross-product retrieval exclusion, LLM cannot change SQL fields or displayed numbers (including malicious/incorrect narrative or provider outage), vector/FTS query results.
18. **Manual verification:** Compare two products, inspect raw count table, ask battery complaint question, follow review citations.
19. **Failure scenarios:** Zero denominator, ambiguous products, stale model version, irrelevant search results, LLM prose asserting a conflicting number (ignored as nonauthoritative; only SQL fields are rendered).
20. **Acceptance criteria:** All frozen SQL totals/percentages exact and rendered directly from immutable typed SQL response fields; conflicting or unavailable LLM prose cannot change displayed values; wrong-product review leakage 0 across both retrieval paths; pgvector-only and FTS-only seeded searches pass, baseline union is stable/deduplicated and Recall@5/MRR@10 are recorded; numeric answer uses SQL even when provider offline; unsupported metric refuses. RRF/reranking is neither required nor enabled unless it measurably improves on that baseline and the developer approves its latency/cost tradeoff.
21. **Deliverables:** Analytics engine, intelligence routing, documented metric glossary and vector/lexical baseline retrieval benchmark.
22. **Limitations:** Fixed supported intents; no arbitrary natural-language SQL.
23. **Risks/mitigations:** Double-counting aspects or source changes; distinct-review denominators and version filter tests.
24. **Checklist:** [ ] SQL tests [ ] typed metric direct-render test [ ] intent routing [ ] review vector + FTS indexes [ ] scoped retrieval both paths [ ] deterministic union and baseline benchmark [ ] citations [ ] no generated SQL execution.
25. **Approval gate:** Developer independently checks sample aggregates and follows mixed-response citations.

### Phase 7 — Support Operations Copilot

1. **Objective:** Create an auditable ticket→draft→human decision workflow with no autonomous effects.
2. **Why:** Support operations need grounded responses and accountable approvals.
3. **Value:** Practical freelance-ready AI-assisted workflow demonstration.
4. **Preconditions:** P3 persisted ticket records; P5 **approved, product-scoped document retrieval and citation/evidence validation**; P2 auth/catalog/audit and shared P1 infrastructure/worker contracts. **P6 customer-intelligence analytics, review retrieval and hybrid fusion are not prerequisites.**
5. **Scope:** Ticket classification, mock order lookup, policy selection, typed response drafts, immutable linked edit/rejection/regeneration revisions, human approval, audit and concurrency protection.
6. **Functional requirements:** FR-12–15 and support subset FR-11.
7. **Technical design:** Deterministic Python state transitions + optimistic revision; synthetic orders read-only; generation requires cited policy; every edit creates a linked child action and supersedes only the prior undecided action; rejection is permanently terminal for that action, but the ticket may request a separately linked new generation.
8. **Components:** Ticket service→classification→mock order reader→retriever→LLM gateway→validator→human decision service→audit.
9. **Modules:** `support`, `retrieval`, `llm`, `audit`, `catalog`.
10. **Files:** Support workflow/state/DTOs, mock-order seed, service/repository/routes, prompt, negative transition tests, UI contract notes.
11. **DB changes:** Create `mock_orders`, then add `support_tickets.mock_order_id` FK (P3 created nullable column without FK); add `support_actions` with same-ticket `parent_action_id`, monotonic `(ticket_id,revision)` and one-active-awaiting partial unique index plus revision-content immutability and status-transition trigger, `approvals` with one immutable terminal human decision per action; ticket workflow/version columns; generation/edit/decision audit events.
12. **API changes:** Create/list/get/classify ticket, draft/edit/decision endpoints and ticket history; POST draft after a rejection creates a new child revision and never edits the rejected action.
13. **Internal dependencies:** P2 role/catalog/audit and `model_runs`, P3 ticket records, P5 approved policy/manual retrieval, validated citations and LLM gateway, plus shared P1 storage/worker contracts; no P6 component.
14. **External dependencies:** One active LLM provider only for generation; deterministic fake for automated tests.
15. **Tasks:** Define transition matrix including rejected→new draft → seed mock orders → implement ticket/classify → retrieve policy → draft/validate → immutable linked edits → approve/reject → regenerate after rejection → audit each event → concurrency tests.
16. **Unit tests:** Transition allowlist, order mismatch, missing warranty, unsupported policy, fabricated citations, edit parent/superseded status/hash/version, mandatory rejection reason, new revision after rejection, no approval of historical action.
17. **Integration tests:** P3→P7 migration creates `mock_orders` before adding the optional ticket-order FK; two simultaneous approval attempts yield one final decision; DB rejects edits/deletion of superseded/rejected action content or lineage and rejected decisions after regenerating a higher-numbered linked draft; a stale/rejected/superseded action cannot be edited or approved; one active awaiting revision per ticket; order read-only; exact approved text hash and actor persisted; provider timeout produces no approval and an individual failed `llm_call` trace; verify support works with P6 analytics/review search disabled.
18. **Manual verification:** Submit a battery-drain ticket; inspect troubleshooting plus policy, edit and approve it. On a separate ticket, reject a draft, generate a new linked revision, inspect preserved rejected text/decision and complete human approval; review event lineage.
19. **Failure scenarios:** Missing product, stale revision, wrong policy, ambiguous mock order, provider outage, approval bypass attempt.
20. **Acceptance criteria:** Every internally finalized draft is `approved` by a human with `actor_id` and decision; impossible to auto-refund/auto-send; duplicate/stale or historical-revision decisions return 409; reject and edit function; rejected draft and decision remain unchanged after generation of a distinct linked revision; at most one awaiting draft; every generation/edit/rejection/approval has traceable audit and model-call/request lineage; cited approved P5 policy accessible; full support flow passes without any P6 service.
21. **Deliverables:** Support copilot API, approval ledger, verified interactive workflow.
22. **Limitations:** No real orders, refund execution, CRM/WhatsApp or outbound delivery.
23. **Risks/mitigations:** Confident but wrong eligibility; evidence validator + qualified wording + forced human review.
24. **Checklist:** [ ] order read only [ ] classification [ ] retrieval [ ] draft [ ] linked edit [ ] reject→new revision [ ] historical rejection immutable [ ] approve current only [ ] audit every action [ ] race test.
25. **Approval gate:** Developer verifies approval cannot occur without actual user event or valid source evidence.

### Phase 8 — Evaluation, LLMOps and Observability

1. **Objective:** Make model quality, retrieval regressions and support safety measurable in running system.
2. **Why:** Operational AI must expose what it does, costs and gets wrong.
3. **Value:** Demonstrable LLMOps, evaluation and engineering accountability.
4. **Preconditions:** P4C integrated model interface, P5/6 RAG and P7 support workflow operating.
5. **Scope:** Frozen suites, SQL/citation/safety gates, run history, prompt registry via Git, tracing, latency/tokens, basic monitoring and optional vendor tools.
6. **Functional requirements:** FR-16/17 and definition-of-done quality evidence.
7. **Technical design:** Offline fixture-driven harness executed through the P3 Redis/RQ shared job ledger (`kind=evaluation`), not ingestion processors; a queued job and its `evaluation_runs` row are created transactionally and reconciled with enqueue. The job ledger owns execution state/retries; `evaluation_runs` mirrors state and stores actual metrics, case counts and hashes only from evaluated cases. No persisted synchronous evaluation mode in MVP (Phase 4 standalone CLI artifacts are separate); trace IDs join jobs/model runs/citations; optional Ragas/Langfuse disabled by default.
8. **Components:** Evaluator→fixture loader→system under test→metric scorer→result store; metrics/log adapters capture operation signals.
9. **Modules:** `evaluation`, `audit`, `llm`, `core`, `infrastructure/monitoring` if justified.
10. **Files:** Evaluation JSONL fixtures, human labeling rubric, benchmark runner, model card, quality-gate config, example trace report, tests.
11. **DB changes:** Create `evaluation_runs` after P3 with `job_id NOT NULL UNIQUE` FK to `ingestion_jobs`; validate `kind=evaluation` at job/run creation; prevent duplicate active suite/dataset/config/model runs with a partial unique index, and index suite/time. Evaluation jobs have no `ingestion_job_records` and do not increment ingestion row counters; prompt registry stays Git-backed.
12. **API changes:** Submit/list/get evaluation runs; POST returns 202 with non-null linked `job_id` and `evaluation_run_id`, GET exposes job ID/status; authenticated monitoring summary if not yet exposed.
13. **Internal dependencies:** Model/prompt version, retrieval scores, audit records, CLI and CI.
14. **External dependencies:** Optional Ragas/Langfuse/Prometheus/Grafana only after core metrics are available.
15. **Tasks:** Freeze/version suites → independently label/adjudicate where feasible and publish rubrics/pending status otherwise → cover independent ABSA aspect/sentiment accuracy, Phase 6 consulted-theme answer coverage, ticket classification, policy applicability, support draft usefulness, retrieval, SQL, citations and safety → verify weak-label provenance and unavailable BiLSTM training evidence → instrument each call ID/cost/latency/status/error → implement deterministic scorers → create `kind=evaluation` queued job + linked run → execute/record actual results without ingestion row records → regression gates → fault injection. No model predictions are ground truth; no external judge or observability vendor is required.
16. **Unit tests:** Metric formulas, ranking ties, citation resolver, token accounting, log redaction and unsupported-case scoring.
17. **Integration tests:** Full evaluation run reproducible by hash; POST returns non-null `job_id` and `evaluation_run_id` linked one-to-one, job has `kind=evaluation`, and GET/job state transitions reconcile through success, failure and retry. DB rejects NULL/duplicate job links; transactional service validation rejects linking a non-evaluation job; concurrent identical active submissions return 409; no evaluation run creates `ingestion_job_records` or fabricates ingestion counts. Injected successful, failed and retried LLM invocations each persist their own provider/model/prompt/usage/latency/status/error trace; CI detects regression in deterministic gates.
18. **Manual verification:** View scores, inspect failures, compare two versions on same dataset hash, locate request→retrieval→draft→approval history.
19. **Failure scenarios:** Judge unavailable, benchmark fixture leak, wrong metric denominator, model/provider outage, oversized traces.
20. **Acceptance criteria:** Every persisted evaluation run has exactly one non-null linked `kind=evaluation` shared-ledger job and actual run artifacts include dataset+config hashes, metrics and environment; queued/failed/retried evaluations maintain consistent job/run states without any ingestion row records or fabricated import counts. Unsupported RAG cases abstain; citation IDs all resolve; successful and failed LLM call attempts individually trace provider/model/prompt version/hash, **provider-reported** token usage where available (`NULL` otherwise), **locally measured** latency, status and redacted error; no raw secrets in trace; an intentionally invalid citation fails regression gate.
21. **Deliverables:** Evaluation harness, run-history API, baseline report, quality gates and trace example.
22. **Limitations:** Small synthetic fixtures are not a statistically representative production guarantee; external judge scores subjective.
23. **Risks/mitigations:** Evaluation theater; publish sample counts, labels, methods, failure examples and known limitations.
24. **Checklist:** [ ] frozen suites [ ] `kind=evaluation` job + required FK [ ] no ingestion row records [ ] queued/failure/retry contract [ ] actual metrics [ ] lineage [ ] regression gate [ ] sanitized trace [ ] failure drill.
25. **Approval gate:** Developer reproduces one evaluation run and validates at least one failure detection.

### Phase 9 — Frontend and End-to-End Integration

1. **Objective:** Deliver one usable web interface spanning both core product capabilities.
2. **Why:** A portfolio demo needs an understandable, interactive user journey.
3. **Value:** Communicates full-stack Applied AI capability and human approval usability.
4. **Preconditions:** API contracts P2–P8 stable and documented; environment runs.
5. **Scope:** Single Streamlit Python app, auth/role navigation, catalog, ingestion, analytics, Q&A, documents, ticket workflow, evaluation and basic ops; no second frontend.
6. **Functional requirements:** FR-18 and user-facing access to all FR-01–17.
7. **Technical design:** Streamlit calls versioned FastAPI HTTP/JSON endpoints through a typed Python API client (Pydantic DTOs or equivalent validated response schemas). Hold access tokens only in per-session server-side `st.session_state`, clear them on logout/expiry; never put tokens in query strings, shared caches or logs. No direct DB/Redis/storage/model/provider calls. Backend enforces authorization, numeric SQL results and workflow transitions. Streamlit reruns must not duplicate POST actions; use explicit submit/confirmation controls and idempotency/version tokens.
8. **Components:** Native Streamlit navigation/forms/tables/charts, upload/job panel, metrics display, citation viewer, document manager, exact-text draft editor and guarded approval/rejection confirmation, audit timeline and evaluation dashboard.
9. **Modules:** `frontend/app.py`, `frontend/pages`, `frontend/components`, `frontend/api_client`, `frontend/tests`; no frontend domain services and no second UI.
10. **Files:** Streamlit entrypoint/pages, API client and response DTOs, session/auth helper, accessible forms, frontend tests, pinned Python dependency manifest, UI demo guide/screenshot assets.
11. **DB changes:** None unless justified by integration bug, then approved migration.
12. **API changes:** No speculative endpoints; fix typed contract mismatches within approved scope.
13. **Internal dependencies:** All essential backend endpoints, auth roles, job state and pagination.
14. **External dependencies:** Pinned Streamlit and a small Python HTTP client; pytest with Streamlit AppTest where suitable. Use built-in navigation, forms and charts; avoid custom CSS/components or additional UI frameworks without approval.
15. **Tasks:** Map existing pages to Streamlit navigation → per-session login/logout and typed API client → loading/error/expired-session states → uploads/analytics → intelligence → docs/approval → ticket edit/approve/reject and revision history → evaluation/ops → E2E polish.
16. **Unit tests:** Streamlit page/helper tests with mocked API client (AppTest where feasible): role/session separation and logout, form validation, typed SQL metric rendering (including zero/N/A despite misleading LLM prose), citations, disabled historical-draft decisions, safe confirmation and rerun-safe POST behavior, retry/error states.
17. **Integration tests:** Real FastAPI contract tests plus Streamlit-to-API integration and documented browser E2E with seeded demo (optional browser automation); verify rejected draft→separate revision with unchanged history; simulate 401/403/409/424/503, expired session and network loss. AppTest alone does not substitute for a real-browser walkthrough.
18. **Manual verification:** Complete both demo journeys in a real browser, desktop and narrow viewport; keyboard-operated approve/reject confirmations, session isolation, logout and expired token handling; inspect empty/loading/error UX.
19. **Failure scenarios:** Token expiration, stale job, nonresolving citation, network loss, stale draft version, zero data.
20. **Acceptance criteria:** All 11 existing demo walkthrough steps visible/operable in the single Streamlit UI; real backend outcomes displayed; SQL-derived metrics rendered from typed fields, never extracted from LLM prose; no hardcoded fake metrics; API RBAC remains authoritative; no cross-session token/data leakage or rerun-triggered duplicate writes; errors not swallowed; exact-text approval, rejection and separately linked revisions reflect persistent audit; narrow screens usable.
21. **Deliverables:** Single Streamlit UI, end-to-end demo fixture, screenshots and Streamlit/UI/API contract tests.
22. **Limitations:** Functional visual design, not elaborate dashboards; no enterprise-design system.
23. **Risks/mitigations:** Streamlit reruns/session state or broad shared caching cause duplicate actions or data leakage; use per-session state, explicit submits, backend idempotency/optimistic versions and no shared user-specific caches. Keep UI thin and defer cosmetic polish.
24. **Checklist:** [ ] login/logout/session isolation [ ] upload [ ] job view [ ] analytics from typed SQL [ ] cited Q&A [ ] docs [ ] exact-text ticket decision/revisions [ ] eval [ ] error states [ ] E2E in browser.
25. **Approval gate:** Developer can perform all 11 steps from the Streamlit browser UI without manually invoking hidden APIs or using a database console.

### Phase 10 — Deployment, Documentation and Portfolio Release

1. **Objective:** Deliver a reproducible, trustworthy demo with complete engineering evidence.
2. **Why:** Reliability, documentation and actual reproducibility determine portfolio credibility.
3. **Value:** Recruiters/freelance clients can inspect architecture, test quality and user journeys.
4. **Preconditions:** P9 E2E UI and P8 quality evidence approved; no unresolved critical security flaw.
5. **Scope:** Clean Compose rebuild, migration/backup recovery, dependency/security checks, setup scripts, final demo data, diagrams, model/data cards, optional secured AWS deployment.
6. **Functional requirements:** FR-18 and final operational definition of done.
7. **Technical design:** Versioned container images, minimal secrets, pinned dependencies, health checks, controlled migrations and rollback plan.
8. **Components:** Backend/UI/worker/DB/Redis/file volume, reverse proxy/HTTPS only when hosted.
9. **Modules:** `docs/deployment`, `infrastructure/docker`, `scripts`, README and CI workflow.
10. **Files:** Comprehensive README, architecture/ER/sequence diagrams, API docs, user demo guide, security checklist, benchmark report, known-limitations list, optional AWS IaC notes.
11. **DB changes:** No new feature tables; migration verification and backup/restore run.
12. **API changes:** Freeze versioned contracts; only verified release bug fixes.
13. **Internal dependencies:** All prior phase gates; final chosen model and data licensing.
14. **External dependencies:** Docker; AWS EC2/S3/HTTPS/DNS optional; budget and resource configuration required if hosted.
15. **Tasks:** Fresh clone/build → seed synthetic demo → migrate → E2E → restore test → security/dependency scan → documentation → demo recording/screenshots → release review.
16. **Unit tests:** Full deterministic suite and static checks rerun on release commit.
17. **Integration tests:** Fresh-container start, restart persistence, DB restore, provider offline and worker retry, no public DB/Redis ports; opt-in real-provider smoke with the selected local Ollama or explicitly authorized hosted provider, recording actual output/trace without requiring paid service in CI.
18. **Manual verification:** Another environment follows README; conduct two user journeys and inspect evaluation/test evidence.
19. **Failure scenarios:** Missing AWS budget, HTTPS misconfiguration, lost volume, model download unavailable, secret committed.
20. **Acceptance criteria:** Clean local instructions work, entire demonstration replayable, a selected real provider has successfully generated and traced at least one grounded answer/draft during manually authorized release verification (offline fake remains sufficient for CI), tests pass with actual logs, docs match code, secrets absent, backup/restore verified, no false production claim.
21. **Deliverables:** Release-ready repository contents (created by developer separately), demo assets, test report, model/data cards and deployment/rollback guide.
22. **Limitations:** Portfolio demo, not SLA-backed SaaS; optional cloud absence does not invalidate local completion.
23. **Risks/mitigations:** Public cloud exposure/cost; default to local demo and require security/budget gate before AWS.
24. **Checklist:** [ ] clean build [ ] migrations [ ] backup/restore [ ] real-provider smoke evidence [ ] end-to-end [ ] security [ ] README [ ] metrics [ ] reproducible demo.
25. **Approval gate:** Developer signs final Definition of Done; optional AWS deployment requires separate explicit permission and verification.

## 24. Phase Dependencies, Critical Path and Cut Lines

```mermaid
flowchart LR
  P0[P0 Audit / decisions] --> P1[P1 Infrastructure]
  P1 --> P2[P2 Database / auth]
  P2 --> P3[P3 Ingestion]
  P0 -.->|relevant NLP decisions and approval| P4A[P4A standalone components]
  P0 -.->|separate approval and artifact evidence| P4B[P4B BiLSTM and resolver]
  P3 --> P4C[P4C NLP integration]
  P4A --> P4C
  P4B -.->|completed or explicitly deferred| P4C
  P3 -->|shared job ledger| P5[P5 Documents / RAG]
  P4C --> P6[P6 SQL / hybrid intelligence]
  P5 --> P6
  P3 -->|ticket records| P7[P7 Support copilot]
  P5 -->|approved document retrieval| P7
  P2 -->|shared auth and audit| P7
  P6 --> P8[P8 Evaluation / LLMOps]
  P7 --> P8
  P8 --> P9[P9 Frontend / E2E]
  P9 --> P10[P10 Release]
```

| Dependency class | Phases | Explanation |
|---|---|---|
| **Strict chain for customer intelligence** | P0 → P1 → P2 → P3 → P4C → P6 → P8 → P9 → P10, with P5 prerequisite to P6; P4A can proceed after its P0 NLP decisions and approval, P4B after its separate artifact/preprocessing gate | Persistence/analytics require source records; standalone ABSA and summarization do not |
| **Strict chain for support** | P0 → P1 → P2 → P3 → P5 → P7 → P8 → P9 → P10 | P5 reuses P3 job ledger; human approval needs P3 tickets, P5 approved document retrieval/citation checks and shared P1/P2 infrastructure/auth/audit; **P6 is not required** |
| **Shared foundation after P2** | P3 owns the `ingestion_jobs` persistence contract before P5 can use upload/status/retry APIs | Do not start P5 document jobs against a job table introduced only in P3 |
| **Parallel work** | P4A is independent of P3; P4B depends on BiLSTM artifact/preprocessing resolution; P4C integrates after P3 + 4A + 4B (or documented 4B deferral). P5 follows P3; P7 may begin after P5 while P6 proceeds independently. | Only P4C requires Phase 3 data persistence/job contracts; shared provider architecture does not force that dependency into standalone NLP components. |
| **Parallel UI preparation** | Frontend wireframes/API mocks after P2; full P9 implementation after core contracts | No second frontend or fabricated backend features |
| **External service gates** | Any provider calls in P5/P7; Redis/Postgres in P1 onward | Provider live smoke is opt-in; stable fake required in CI |
| **Delay safely** | RRF/reranking, LangGraph, Langfuse, Grafana, AWS, S3, confidence-based model/LLM routing | NLP primary/fallback model choices are specified in Phases 4A–4C; neither pgvector nor PostgreSQL FTS may be cut; optional rank enhancements are not prerequisites |
| **Simplest MVP cuts** | Required pgvector + FTS with deterministic deduplicated union instead of RRF/reranking; explicitly approved P4B deferral with documented temporary behavior; template-based support draft if no LLM reachable *only as a clearly labeled demo fallback* | **Do not** represent a template fallback as a working generative LLM feature; final DoD requiring LLM integration is conditional on demonstrating a real chosen provider separately |

**Critical path decision:** P5 can proceed after P3 without waiting for P4 sentiment modeling, allowing early RAG risk discovery. P7 can proceed once P3 ticket persistence and P5 approved document retrieval/citation validation are ready, independently of P6. P9 Streamlit implementation happens late to keep API/domain contracts stable, but UI wireframes and user-journey tests should be designed early. A core phase remains incomplete if its documented acceptance test is not executed.

**Per-phase introduction map:** P0 decisions/governance; P1 root build/config/Compose/CI and backend shell; P2 DB/auth/catalog/audit/shared run lineage (`model_runs.job_id` nullable without FK); P3 ingestion/source data, job ledger and model-run job FK; P4A standalone ABSA/summarization; P4B BiLSTM/resolver; P4C NLP persistence/integration; P5 document parsing/RAG using P3 job contracts; P6 review-search/analytics/intelligence; P7 support state machine/approvals; P8 evaluation artifacts and optional monitoring; P9 `frontend/`; P10 deployment/security/demo docs. Do not scaffold empty service directories in advance merely to match a tree.

## 25. Codex Implementation Governance

### 25.1 Mandatory operating loop

1. Read the currently approved `BUILD_PLAN.md` phase and `AGENTS.md`.
2. Inspect only the relevant existing ReviewIQ code; never assume an empty workspace or touch the separate NLP repository.
3. State task-level design and expected files before edits; flag discrepancies with approved ADRs.
4. Implement **only** approved scope using typed boundaries and current conventions.
5. Write unit/API/integration tests for changed behavior, including negative/failure cases.
6. Execute tests if authorized by the developer's current instruction; otherwise explicitly report **NOT RUN** and give exact commands for developer execution. The developer remains responsible for verification.
7. Quote actual test output, counts and commands; never invent success.
   Use one Windows CMD script per future phase for independent developer verification. Keep instructions concise, reuse successful evidence and repeat checks only when relevant changes or failures justify it.
8. Perform or document human manual verification, including evidence and limitations.
9. Review changed files for security, architecture drift, dead code, imports and secret exposure.
10. Update the relevant design docs and actual implementation status.
11. Record blockers, known limitations and remaining risks; include a precise file-change summary.
12. Commit only after developer review/approval; never push, deploy, change billing or modify external systems without explicit instruction; **stop** before next phase until approved.

**Hard prohibitions:** no fabricated metrics/tests/deployment status; no new unapproved frameworks, no hidden migrations, no unrelated rewrites, no copied proprietary data, no hardcoded credentials, no unreviewed LLM SQL execution, no autonomy to issue refunds, no claim that a mock integration is real. If the approved plan conflicts with reality, propose an ADR change and stop the affected scope.

### 25.2 Tracking files and required content

Create the final documentation set listed in §30 progressively in the phases that deliver its subject matter. Reuse existing material and link the owning document for each topic. Retain governance records.

| File | Purpose | Minimum contents / update rule |
|---|---|---|
| `IMPLEMENTATION_PLAN.md` | Scope of currently approved phase | Phase ID, requirements, step order, files/modules, schemas, DB/API changes, test commands, out-of-scope list, dependencies; updated before code edits |
| `PHASE_STATUS.md` | Authoritative progress, approvals and blockers | Record status, approver and links to evidence. Keep detailed execution plans and test results in their owning records |
| `ARCHITECTURE_DECISIONS.md` | Change control | ADR ID/status/context/options/decision/tradeoffs/impact/reversal trigger; document deviations before coding |
| `TEST_REPORT.md` | Actual verification for implementation gates | Environment, commands, results, skips, evidence links and limitations. Link existing validated artifacts instead of copying reports |
| `AGENTS.md` | Repository working rules | Scope, safety and verification conventions. Link to status, contracts and decisions |

### 25.3 Reusable Codex phase implementation prompt template

> **Role:** Implementer for ReviewIQ. Read `BUILD_PLAN.md`, `AGENTS.md`, the active `IMPLEMENTATION_PLAN.md`, and approved ADRs.  
> **Approved phase:** `[P# — name]`. **Do not** implement future phases, change unrelated code or create a new repository.  
> **Task:** `[specific scope / FR IDs]`. Inspect existing relevant code first. Report discrepancies before editing. Preserve the three-tier modular monolith, router→service→repository boundaries, PostgreSQL source of truth, and testability.  
> **Constraints:** No secrets, no arbitrary generated SQL, no unapproved dependencies, no real order/refund actions; use current schemas/migrations and typed interfaces. Preserve old data and create idempotent operations.  
> **Deliverables:** `[files, routes, migrations, tests, docs]`. Write negative tests as well as happy paths.  
> **Testing instruction:** `[developer chooses: execute tests and show actual output | write tests, do NOT execute, provide exact commands]`. Never claim unexecuted tests passed.  
> **Response:** Summarize inspected files, decisions, files changed, DB/API impact, tests/actual status, manual verification instructions, risks and phase completion checklist. Do not commit/push/deploy or start next phase without developer approval.

### 25.4 Reusable completion report template

| Field | Expected report |
|---|---|
| Phase/scope | `P#`, FR IDs and implemented behavior |
| Design deviations | Any ADR changes or `none` |
| Changed files | Relative path + concise reason |
| Schema/API changes | Migration and endpoint contracts; compatibility notes |
| Tests | Command; actually passed/failed/skipped/**not run**; supporting logs |
| Manual checks | Steps executed, observed output, or pending |
| Security/reliability | Failure cases verified, secrets/PII scan, important residual risks |
| Acceptance | Checklist item → evidence or blocker |
| Decision needed | Explicit user approval request; no implied approval |

**Developer gate:** run targeted unit/integration tests, inspect actual file diff and API behavior, update four tracking files, then mark `approved`; Codex may not silently advance. If the developer has instructed Codex not to run tests, the phase must remain `pending_review` until the developer runs them and records evidence.

## 26. Frontend and Demonstration Design

**Choice:** One Streamlit Python app using built-in pages, forms, tables, charts and expanders. All business operations go through the FastAPI HTTP/JSON API using a typed/validated Python client; no direct DB, Redis, private storage, worker, model or LLM provider access from the UI. Avoid custom CSS, component libraries and a second frontend. React/TypeScript/Vite is deferred under ADR-002.

**Session and action contract:** Login/logout uses FastAPI authentication; hold per-user access tokens in server-side Streamlit session state only (not URLs, shared caches or logs), clear on expiry/logout, and recheck API authorization for every action. Use explicit forms/submits and confirmation of the exact draft/revision to avoid Streamlit reruns issuing duplicate POSTs; send existing idempotency keys and optimistic versions. Never cache user-specific tickets, policy evidence or credentials across sessions.

| Page | Responsibility and API | Essential states |
|---|---|---|
| Sign-in | `/auth/login`, `/auth/me` | Disabled user, incorrect password, expired session |
| Home / Overview | `/analytics/overview`, job and system summaries | Loading, zero reviews, unknown sentiment, API outage |
| Products and Review Upload | `/products`, `/ingestions/reviews`, `/jobs/{id}` | Drag/drop, validation errors, queued/running/partial/failed/succeeded, retry |
| Review Analytics | `/reviews`, `/analytics/aspects`, `/trends`, `/compare` | Direct rendering of typed SQL values with denominators, date/product filters, no-data trends |
| Customer Intelligence | `/intelligence/ask`, `/retrieval/search` | Immutable typed SQL metrics shown directly (never from LLM prose), qualitative explanation, expandable review citations, unsupported question |
| Knowledge Library | `/documents`, `/documents/{id}`, `/documents/{id}/approve` | Upload/progress/approval/version, failed extraction, expired policy |
| Knowledge Q&A | `/knowledge/ask` | Answer vs insufficiency, citation links to page/chunk, provider error |
| Support Tickets | `/tickets`, `/tickets/{id}`, `/classify`, `/drafts`, `/decision` | Product/order selection, proposed draft, citation pane, immutable rejection and linked regeneration history, approve/reject modal, stale revision 409 |
| Evaluation | `/evaluations/runs` and `/runs/{id}` | Measured metrics, sample counts, failures, run hashes, no pretend scores |
| Operations / Audit | `/jobs`, `/audit/events`, `/health/ready` | Admin-only access, failure/trace IDs, sanitized logs |

**Cross-cutting components:** numerical displays bind only to immutable typed SQL response fields; any generated text is visually separate and cannot author/override metric values. Streamlit page navigation by role; resilient typed Python API client; form validation; text error with `request_id`; built-in table/filters, status display, citation expander, job progress panel, guarded approval confirmation that displays **the exact final text**; loading/empty/offline states; keyboard focus handling where supported. No “send/refund” button in MVP. Keep UI timestamps user-local with explicit timezone and SQL metric interval shown in UTC or chosen reporting timezone.

**Demo walkthrough / expected observable behavior:**

1. Log in with a seeded analyst account; upload a synthetic or properly licensed reviews CSV.
2. Open import job and show accepted/duplicate/rejected row counters and error examples.
3. View sentiment distribution and per-aspect complaints with correct denominators.
4. Select two products; compare battery and sound feedback using SQL results.
5. Ask why battery complaints recur; expand cited review IDs; ask a numeric follow-up and display the authoritative typed SQL result directly, including denominator and SQL origin.
6. Log in as admin; upload a warranty PDF; wait for extraction/indexing; approve the correct version.
7. Ask a supported warranty question and follow page/chunk citation; ask an unsupported question and see abstention.
8. Log in as support agent; create a ticket against a synthetic product/order.
9. View ticket category and retrieved troubleshooting/policy evidence; generate a cited draft.
10. Edit the draft and approve it; on a **separate ticket**, reject a draft, generate its separate next revision without altering the rejection, and inspect actor/revision/event history.
11. As admin, view evaluation metrics with dataset size and run hash; inspect a deliberately failed/blocked case.

**Minimum responsive/a11y criteria:** usable with keyboard at 320px+ content widths where practical; readable tables may scroll horizontally; approval action has explicit confirmation; errors are announced in text, not color alone; citation/source disclosure works without hover.

## 27. Deployment Architecture and Operational Runbook

### 27.1 Required local demonstration

**Compose services:** `frontend` (Streamlit Python server), `api`, `worker`, `postgres` with pgvector extension, `redis`. Persist Postgres, Redis if configured for broker durability, private uploads, and Hugging Face model cache (configured with `HF_HOME`) on appropriate named volumes so container recreation alone does not trigger repeated downloads. The same application behavior must work locally and in Docker; host Ollama may initially serve the primary LLM to containerized app services through configurable connectivity. Do not expose Ollama publicly by default. Reverse proxy optional locally; browser connects to Streamlit, and the Streamlit server calls FastAPI over the internal Compose network with per-session credentials. No frontend DB/Redis/storage access; no public database or Redis ports. Health checks and startup dependency checks are required. Seed only synthetic/demo-approved data. Model files may be mounted/downloaded with documented checksums and access conditions; don't assume included large binaries.

**Clean deployment checks:** documented `.env` placeholders, model provider selection (Ollama local host adapter or hosted OpenAI server-side API key), `docker compose up --build`, migrate DB, seed demo, verify `/health/ready`, run E2E, stop/restart, verify data remains. Backup with native PostgreSQL dump/restore script and hash/size check. Never bind Postgres/Redis directly to public network interfaces.

### 27.2 Optional minimal AWS demonstration

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| RP[EC2 reverse proxy]
  RP --> UI[Streamlit UI server]
  UI -->|internal HTTP / JSON| API[FastAPI container]
  RP -->|optional authorized /api route| API
  API --> PG[(Private PostgreSQL)]
  API --> RD[(Private Redis)]
  RD --> WK[RQ worker]
  WK --> PG
  API --> S3[(Private S3 if adopted)]
  WK --> S3
  API --> LLM[External LLM over HTTPS]
```

**MVP hosting approach:** a single secured EC2 instance running Compose + reverse proxy + HTTPS (including Streamlit WebSocket forwarding), with PostgreSQL in a private container volume, is simplest and cheapest operationally (but couples failure domains). A managed database (RDS), S3, ALB, CloudWatch, EBS snapshots and a domain can improve isolation/durability, but all **incur ongoing costs**. No public DB/Redis ports; HTTPS with verified certificate; minimal EC2 security group ingress (443, controlled SSH/SSM); role-based S3 credentials, restricted S3 bucket, no static keys baked into image; instance sizing from measured RAM including model inference. Document backup location, secret setup, rotation and restore test.

**Release/rollback:** tag image and Alembic revision; back up database before migration; deploy migration on controlled service startup; health/E2E smoke; rollback application image only if DB schema remains compatible; otherwise restore validated backup with documented data-loss implications. One-off migration may be irreversible; ADR and explicit approval required. No production readiness claim.

**Cloud gate:** separate approval for AWS account access, domain, spending limits and public exposure; local demo remains fully functional if AWS is not deployed. Never publicly share seeded credentials or open Ollama administration to the internet.

## 28. Risk Register and Fallback Strategy

Likelihood and impact are planning estimates (`L/M/H`), **not observed failure rates**. Each row specifies how to prevent, detect and respond.

| Risk / cause | Likelihood / impact | Prevention | Detection | Mitigation / fallback |
|---|---|---|---|---|
| Legacy BiLSTM metrics unreproducible or leakage in split | M/H | Phase 0 split/provenance audit | Frozen held-out evaluation divergence | Keep reuse gated and bring any replacement or deferral to the developer |
| Dataset rights unclear or redistribution prohibited | M/H | Document license and provenance before import | Missing license or ambiguous usage terms | Synthetic/authorized sample only; do not publish raw restricted reviews |
| ABSA generalization unverified | H/M | Run the Phase 8 independent aspect/sentiment suite when human labels are available; otherwise publish the rubric and pending status while preserving provisional regression evidence | Evaluation labels are unavailable, weak, or derived from model outputs | Do not claim accuracy; do not use existing model predictions as gold labels; keep model experimentation frozen |
| TensorFlow/model memory or Python mismatch | M/M | Isolate model env, pin versions, CPU smoke | Import/load failure, OOM, slow p95 | Use the verified runtime, lazy loading and smaller batches. Escalate unresolved compatibility. |
| LLM API cost/outage or Ollama unavailable | M/H | Quotas, timeouts, one configured provider | 429/5xx, cost metrics, health error | Typed failure/abstain; offline fixtures for CI; do not pretend template is LLM |
| Embedding model/dimension drift | M/H | Pin embedding version and vector dimension | DB check/metadata mismatch | Re-embed new namespace; revert active index |
| PDF/DOCX parsing failure or malicious file | H/M | Allowlist, limits, safe extraction | Failed parse/virus-like content warnings | Quarantine/reject with reason; TXT equivalent only if user-approved |
| Retrieval misses or cross-product contamination | M/H | Metadata filter before rank, frozen relevance cases | Filter violation, Recall@K regression | Temporarily disable a failing retrieval path during diagnosis and use the remaining filtered path to isolate the issue. Restore and verify both required vector and lexical retrieval paths before MVP acceptance; a vector-only configuration does not satisfy the final Definition of Done. |
| Fabricated citation/policy claim | M/H | Validate retrieved IDs and evidence scope | Citation validator and human review | Abstain; block approval until correction |
| LLM prompt injection from source/ticket | H/H | Treat context as untrusted, disable tools | Adversarial gold cases, trace anomalies | Refuse unsafe completion; manual ticket handling |
| Wrong SQL denominator or double count | M/H | Metric glossary and deterministic query tests | Fixture mismatch, manual spot check | Disable affected metric; fix query, rerun suite |
| Redis job loss or duplicate processing | M/H | Persist job truth, leases, unique keys, retry cap | Stale queued/running jobs and counter mismatch | Reconciliation scan, replay failed only, inspect job ledger |
| Approval race or unauthorized transition | M/H | Transactional revision guard and RBAC | Concurrency/security tests, audit anomalies | Reject stale requests, lock draft pending investigation |
| Frontend effort overtakes backend work | M/M | Minimal components, finish API contracts first | UI task scope inflation | Defer cosmetic charts, use tables, keep one UI |
| Compose/deployment incompatibility | M/M | Pinned images and clean machine test | Rebuild/readiness failures | Revert image tag; local-only demo |
| AWS misconfiguration, exposure or cost | M/H | Explicit deployment/budget gate, private networking | Security-group review, billing alert | Shut down public demo, return to local; rotate secrets |
| Codex-generated defects or scope drift | H/H | One approved phase, diff+test+ADR gates | Unrelated files, test failures, new deps | Revert unapproved work; isolate smaller tasks |
| Trace contains PII/secrets | M/H | Redaction and retention policy | Synthetic secret canary/log scan | Disable tracing, purge affected demo traces, rotate exposed credentials |

**Fallback order:** preserve correctness and auditability first; use simpler NLP and baseline pgvector + PostgreSQL FTS retrieval if optional ranking upgrades regress; show deterministic SQL where numeric proof is needed; return `insufficient_evidence` or `needs_manual_handling` rather than generate ungrounded support content; keep reproducible local deployment over insecure public hosting.

## 29. Deferred Features and Why

| Feature | Classification | Reason not core | Reconsider when |
|---|---|---|---|
| Real Shopify, CRM, customer database APIs | Future | OAuth, data protection, side effects, rate limits and contracts | Authorized client project with real integration need |
| WhatsApp or email automation | Future | Delivery and account reputation risk | Explicit outbound approval/delivery requirements exist |
| Multi-tenant SaaS, billing, subscriptions | Future | Isolation, account recovery, legal and billing complexity | Verified product/customer demand |
| Autonomous refunds, replacements and order changes | Explicit non-goal | Consequential financial actions not suitable for portfolio agent | Governed production workflow and formal controls—not this build |
| Kafka, Kubernetes, microservices | Future | Expensive operational burden for one developer | Measured load or team boundaries require them |
| Complex multi-agent orchestration / LangGraph | Optional future | Deterministic approval flow easier to inspect | Actual conditional branching/checkpoint complexity emerges |
| Model fine-tuning or large custom ABSA training | Optional future | Dataset license/label and compute cost; weak labels misleading | Baselines are evaluated and high-quality annotations available |
| OCR scanned PDFs / image understanding | Optional future | Extraction complexity, performance/quality uncertainty | Validated sample need and dedicated evaluation |
| RRF and reranking (not pgvector or PostgreSQL FTS) | Optional enhancement | Baseline vector + lexical paths and deterministic union are core; rank enhancements must demonstrate measurable benefit and acceptable latency/cost | Frozen Recall@K/MRR comparison justifies and developer approves enabling |
| Langfuse, Ragas, Prometheus, Grafana | Optional enhancement | Extra services, maintenance, privacy and eval-judge uncertainty | Core traces/metrics tested and clear incremental value |
| MinIO, S3, RDS and full AWS hardening | Optional enhancement | Local private volume/Postgres sufficient | Cloud demo chosen and cost/security approved |
| Policy recommendation or automatic eligibility verdict | Future | Legally/business-sensitive eligibility decisions | Proper rules, legal review and data access exist |

## 30. Definition of Done, Final Assumptions and Review Checklist

- [ ] Complete, implementation-aligned documentation exists in `PRD.md`, `DESIGN_SYSTEM.md`, `ARCHITECTURE.md`, `DATABASE.md`, `SECURITY.md`, `CODE_STYLE.md`, `TESTING.md`, `AGENTS.md`, `UX_FLOWS.md`, `API.md`, `MODEL_CARD.md`, `DATA_CARD.md`, `EVALUATION.md`, `DEPLOYMENT.md`, `DEMO_GUIDE.md` and `README.md`. Existing governance documents are retained.

### 30.1 Product-level Definition of Done

The project is **complete as a portfolio MVP only when every required check has actual evidence**:

- [ ] Both customer-intelligence and support journeys are executable in the single Streamlit UI through FastAPI (with no direct UI access to the database, queue, or LLM provider).
- [ ] Product/review/ticket ingestion handles correct, invalid and duplicate inputs with row counts and retry history.
- [ ] Source text remains unchanged; annotations are separately versioned and bound to model runs.
- [ ] Release evidence identifies evaluated suites, deferrals and unavailable data. Phase 8 measures ABSA aspect and sentiment accuracy against independent labels where available; otherwise it publishes the labeling rubric and marks evaluation pending. The exact historical BiLSTM training subset is unavailable and its metrics remain unverified. Where model selection or threshold evaluation is performed, use isolated splits and disclose weak labels. Unresolved rights block reuse or distribution of the affected data/artifact.
- [ ] SQL analytics have exact independently verified fixture totals, defined denominators and correct product/date/pipeline filters; authoritative numbers are rendered directly from immutable typed SQL fields, never recovered from generated prose.
- [ ] Both pgvector and PostgreSQL FTS retrieval paths work with scoped document and review evidence; their deterministic deduplicated union is tested, while RRF/reranking require a separate measured-improvement justification and are not MVP gates.
- [ ] Review Q&A references actual review IDs; document RAG cites persisted approved source chunks/pages.
- [ ] Unsupported questions lead to visible abstention; citations are resolvable; injected document instructions do not control behavior.
- [ ] Ticket workflow can classify, draft, edit, approve and reject; rejected draft and human decision remain permanently traceable when a separately linked later revision is generated, only an approved current revision is internally finalized, all generation/edit/decision events are audited and no external refund/order/email action exists.
- [ ] Evaluation runs report actual datasets, configs, outcomes and failure cases; every persisted run links to a real `kind=evaluation` shared-ledger job without fabricated ingestion rows/counts; no invented model-performance claims.
- [ ] Structured logs and linked request/job/model/approval identifiers make failures explainable; each LLM call attempt (including failures/retries) has its own provider/model, prompt version/hash, provider-reported token usage where available (`NULL` otherwise), locally measured latency, status and sanitized error trace. At least one actual chosen-provider grounded answer/draft has been generated and traced at the release gate; deterministic fake-provider tests alone do not satisfy the final MVP.
- [ ] Unit, API, DB, retrieval, worker recovery, security and E2E checks pass with recorded commands/results.
- [ ] Fresh Docker Compose deployment starts correctly; P2→P3, P3→P7 and P3→P8 FK migration ordering, restart persistence and backup/restore documented and tested.
- [ ] Documentation includes architecture, schema, API contracts, README/runbook, model card, data licensing, demo walkthrough, evaluation report, ADRs and known limitations.
- [ ] All high-severity security findings resolved or release withheld; demo credentials and private DB not publicly exposed.
- [ ] Developer has explicitly approved each completed phase and the final release gate.

**What DoD does not imply:** production certification, enterprise security audit, real integration, zero hallucinations outside tested cases, statistical generalization to arbitrary domains, SLA, payment/return decision capability or automated agent autonomy.

### 30.2 Assumptions requiring developer approval — USER DECISION REQUIRED

| ID | Proposed assumption/choice | Reason to revisit |
|---|---|---|
| A-01 | E-commerce/headphones demo uses one organization and 3 seeded roles | Broader domains/tenancy affect schema and auth complexity |
| A-02 | **Developer-selected:** one thin Streamlit Python UI over typed FastAPI HTTP/JSON; formalize in ADR-002 during Phase 0 | Revisit only if Streamlit demonstrably cannot satisfy required approval, evidence or accessibility workflows; no frontend split |
| A-03 | FastAPI/SQLAlchemy/Alembic, Postgres/pgvector/FTS | One transactional source of truth and typed backend |
| A-04 | Redis/RQ workers and private local upload volume | Moderate async needs without S3/MinIO complexity |
| A-05 | English-first sentiment and open-ended aspects with optional versioned category mapping | Phase 8 evaluates aspect/sentiment accuracy when independently adjudicated labels are available; absent labels keep the quality claim pending |
| A-06 | **Resolved MVP direction:** retain legacy BiLSTM for overall sentiment, use untuned Qwen 3.5 2B via Ollama for ABSA/summarization, use finalized v6 as the sole traditional ABSA fallback, and retain FLAN-T5-small as a disabled future summarization fine-tuning candidate. Mixed ABSA is derived from evidence. Fine-tuning is deferred. | Legacy artifact/data rights, label integrity, leakage and reproduced metrics remain open. ABSA consolidation evidence is recorded under NLP-014. |
| A-07 | Sentence Transformers 384-D embedding model, pinned artifact | CPU speed, storage and upgrade strategy |
| A-08 | **Resolved MVP direction:** Ollama with Qwen 3.5 2B is the selected local primary provider for ABSA and summarization through a typed adapter | Developer reports local Q8_0 model/license; target runtime identity, resource use, privacy and quality require verification; settings remain configurable |
| A-09 | Deterministic support workflow, not LangGraph | Human approval logic simpler to verify |
| A-10 | Custom evaluation/logs required; Ragas/Langfuse/Grafana optional | Avoid observable-but-untested infrastructure sprawl |
| A-11 | Only synthetic/licensed demo data; synthetic orders | Data and policy redistribution rights unknown until confirmed |
| A-12 | **Resolved MVP direction:** application runs locally and reproducibly through Docker/Compose with consistent behavior; AWS is deferred/optional and separately approved | Validate clean local/container parity, persistent model caching and deployment resource use |
| A-13 | Proposed file-size, batch-size and evaluation-case counts are tunable gates, not existing facts | Revisit after measured hardware and labeled-data availability |

### 30.3 Legacy source references examined for architecture planning

- [Existing repository](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system)
- [README and claimed project overview](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system/blob/main/README.md)
- [Flask routes and Keras model loading](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system/blob/main/app.py)
- [spaCy/Transformer ABSA heuristics](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system/blob/main/absa.py)
- [Ollama ABSA wrapper](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system/blob/main/absa_with_llm.py)
- [Legacy MySQL DDL](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system/blob/main/nlp_app_db.sql)
- [Dependency manifest](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system/blob/main/requirements.txt)

These sources support a **provisional code-level inspection**, not a verified reproduction of training, data license, model accuracy, runtime behavior or test quality. Where the Phase 0 audit cannot establish facts, record **PENDING**, never assume success. Current decision state: **DECISION RESOLVED** for MVP model direction; **EVIDENCE PENDING** for dataset provenance/licensing, labels, leakage, BiLSTM reproduction and model/runtime evaluation; **ABSA COMPONENT COMPLETE; NEW APPLICATION FOUNDATION NOT STARTED**. Phase 0 is not complete until its acceptance criteria and approval gate are satisfied.

---

**Planning decision status:** The NLP and local/Docker direction is developer-approved. Standalone ABSA consolidation is complete. See PHASE_STATUS.md for Phase 0 closure items, affected reuse gates and application phase approvals. Review the audit outcomes, schema constraints, MVP cut line and permitted data at sign-off.


### P5 implementation evidence (2026-11-30)

The baseline document/RAG implementation and focused/live validation are recorded in TEST_REPORT.md and P5_LIVE_EVIDENCE.json. Runtime contracts and limitations are recorded in ARCHITECTURE_DECISIONS.md. The developer accepted P5 on 2026-12-01; see PHASE_STATUS.md. At this planning checkpoint P6 was unapproved; it was later authorized and accepted as recorded in PHASE_STATUS.md.


## Phase 6 qualitative implementation amendment

The approved local CPU explanation path uses persisted NLP labels and validated quote selection. The application renders representative feedback, returns supporting citations and separately identifies consulted reviews. SQL remains the source for aggregate answers.
