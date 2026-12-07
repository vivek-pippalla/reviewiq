# ReviewIQ — Codex Phase Prompt Pack

**ABSA baseline:** Reuse the finalized component defined in BUILD_PLAN §13.3 and ADR NLP-014. Keep model behavior frozen; Phase 8 owns independent quality evaluation. Never use model predictions as labels. If independently adjudicated human labels are unavailable, provide the rubric and mark accuracy evaluation pending. Reopen implementation only for actual integration defects.

**Project:** ReviewIQ — Customer Review Intelligence & Support Operations Copilot\
**Master specification:** `BUILD_PLAN.md`  
**Persistent agent instructions:** `AGENTS.md`  
**Status and authorization:** See `PHASE_STATUS.md` for standalone ABSA completion and phase-specific approvals.

## How to use this file

1. Keep this file at `docs/development/CODEX_PHASE_PROMPTS.md`.
2. Before each phase, read that phase in `BUILD_PLAN.md` in full. The master plan remains authoritative for its 25-field specification, schemas, dependencies, acceptance criteria and gate.
3. Check `PHASE_STATUS.md` and approved ADRs when those records have been created. Confirm prerequisites; a missing tracking file before its planned Phase 0 creation is not evidence of implementation failure.
4. Copy only the prompt for the phase being authorized into Codex.
5. Never execute multiple phases in one task. Review evidence and explicitly approve each next phase.
6. If implementation reality conflicts with the plan, stop the affected work and propose an ADR; do not silently redesign.

### Source-of-truth order

1. Latest explicit developer instruction and phase approval.
2. Accepted ADRs in `ARCHITECTURE_DECISIONS.md`.
3. `BUILD_PLAN.md`.
4. `AGENTS.md` for persistent working rules.
5. This prompt pack.

**Interpretation:** The developer has selected Streamlit and a flexible phase-based schedule, but has not authorized Phase 0 or subsequent implementation by selecting a framework. Only explicit phase authorization permits work; the existing 11-phase roadmap and gates remain unchanged.

### Selected project direction (implementation not yet approved)

ReviewIQ combines (A) customer intelligence from e-commerce reviews using ingestion, NLP, SQL analytics and evidence-grounded RAG, and (B) support ticket assistance using approved documentation, read-only synthetic order lookup, grounded drafting and mandatory human approval.

The selected stack in the current `BUILD_PLAN.md` is **Python + FastAPI + Pydantic + SQLAlchemy 2 + Alembic**, **one Streamlit Python frontend over typed FastAPI HTTP/JSON**, PostgreSQL/pgvector/FTS, Redis/RQ, private local file storage, Pytest, Docker Compose and GitHub Actions. The frontend choice is developer-selected for planning and must be recorded in ADR-002 during Phase 0; it does not approve implementation. Use a modular monolith and route→service→repository boundaries. FastAPI is already selected in ADR-003 and the technology stack; do not add Flask or another web framework. No microservices, Kafka, Kubernetes, arbitrary LLM-generated SQL, autonomous refunds/replacements or automatic outbound messages in the MVP.

## Prompt 0 — Discovery, Existing NLP Audit and Architecture Finalization

```text
Authorization: documentation and discovery only; no application implementation.

Read BUILD_PLAN.md in full, especially the complete Phase 0 specification and all acceptance criteria. Read AGENTS.md if present. Attempt read-only inspection of https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system and accessible artifacts; never modify that separate repository.

The developer-resolved MVP NLP direction is: retain the legacy BiLSTM for whole-review sentiment without replacing or fine-tuning it; use untuned `qwen3.5:2b` via Ollama as primary for ABSA and summarization; use finalized v6 in `absa.py` with `yangheng/deberta-v3-base-absa-v1.1` as the sole traditional ABSA fallback and retain `google/flan-t5-small` as a disabled future summarization fine-tuning candidate; expose ABSA `positive`, `negative`, `neutral`, and evidence-derived `mixed`, with internal `unknown` abstention; defer fine-tuning until after MVP. FastAPI and local/Docker-first remain selected; AWS is optional/deferred. See the local ABSA history (`evaluation/absa_history.md`) for the completed validation and its scope. Remaining Phase 0 evidence is tracked in PHASE_STATUS.md.

Audit dataset provenance/licensing, preprocessing, train/validation/test splits, exact and near-duplicate leakage, human versus rating-derived weak labels, model architecture/training, reported metrics, reproducibility, ABSA, summarization, inference, persistence, dependencies, tests and deployment assumptions. Classify every component REUSE, REFACTOR, REBUILD, RETIRE or PENDING INVESTIGATION with evidence. Treat the legacy project's reported accuracy and dataset-size claims as UNVERIFIED unless independently reproduced.

Validate the proposed FastAPI modular-monolith architecture, the developer-selected thin Streamlit client (typed FastAPI-only HTTP/JSON and per-session auth), PostgreSQL/pgvector/FTS, Redis/RQ, storage/provider boundaries, SQL-vs-RAG routing and human approval workflow. Preserve the NLP decisions in `ARCHITECTURE_DECISIONS.md`; ensure no React/Vite/TypeScript obligations remain. Resolve only evidence-supported decisions; mark developer-dependent choices DECISION REQUIRED. Create the Phase 0 documentation and FR-01–FR-18 traceability matrix specified in BUILD_PLAN.md, using existing `PHASE_STATUS.md` and `AGENTS.md`. Record unavailable evidence with its impact and affected reuse gate. Phase 0 sign-off remains explicit. `IMPLEMENTATION_PLAN.md` is created before the first authorized implementation phase; `TEST_REPORT.md` is created/updated at its test gate.

If source material is inaccessible, mark it PENDING with the reason; never claim it was inspected. Continue unrelated discovery and block only decisions dependent on missing evidence. Specifically verify dataset provenance/licensing, human versus weak labels, split and duplicate leakage integrity, BiLSTM reproducibility, selected model IDs/revisions and runtime assumptions. Record the unavailable exact training subset and affected rights/trust gates. The Phase 0 independent ABSA evaluation deferral is historical and superseded by the Phase 8 evaluation plan; keep accuracy pending until independent human labels are available. Keep finalized ABSA marked complete and the application phases marked according to PHASE_STATUS.md. Do not require exact subset reconstruction for unrelated work.

Restrictions: no app code, scaffolding, dependency installs, runtime infrastructure, dataset redistribution, legacy-repository changes or Phase 1 work. The user selecting Streamlit does not itself authorize Phase 0 implementation or later phases. Do not invent findings, tests, metrics or approvals.

Report inspected/inaccessible sources, evidence, reuse decisions, architecture trade-offs, required user decisions, risks, exact changed files and a COMPLETE/PENDING/BLOCKED checklist. Stop and wait for explicit approval.
```

---

## Prompt 1 — Repository Foundation, Runtime Configuration, Docker Compose and CI

```text
Prerequisites: Phase 0 design accepted and Phase 1 explicitly approved in PHASE_STATUS.md. Read BUILD_PLAN.md Phase 1 in full, AGENTS.md, accepted ADRs and PHASE_STATUS.md. Inspect the real repository; do not assume it is empty. Present the intended changes before editing.

Implement only Phase 1: compatible/pinned Python runtime and dependencies; FastAPI application shell and lifecycle; environment settings; safe configuration validation; structured logging and request/correlation IDs; liveness/readiness endpoints; Dockerfiles and local Docker Compose services; health checks and persistent volumes; Git hygiene; formatter/linter/type-check/test configuration; GitHub Actions CI; minimal backend shell and local developer instructions.

Use FastAPI, not Flask. Evaluate Python 3.11 and 3.12 while retaining the working Python 3.10 environment. Verify the BUILD_PLAN CPU policy on one ML worker and document reproducible offline startup with persistent pre-staged caches, including the Transformers tokenizer metadata lookup. Preserve ABSA inference. Record frontend framework/runtime compatibility for future Phase 9 but do not implement Streamlit in Phase 1. Keep secrets out of source, images and logs. Do not create empty future modules or implement database domain models, auth, ingestion, NLP, RAG, analytics, support or frontend features unless Phase 1 explicitly requires a minimal foundation.

Test startup, settings validation, health/readiness, Compose health and CI commands. Report exact commands and actual output; label unexecuted tests NOT RUN. Deliver foundation files, docs, test report and changed-file list. Stop; do not begin Phase 2, commit, push or deploy without approval.
```

---

## Prompt 2 — Database Foundation, Authentication, Catalog, Audit and Shared Model-Run Lineage

```text
Prerequisites: Phase 1 completion approved and separate Phase 2 implementation authorization recorded in PHASE_STATUS.md. Read the complete Phase 2 specification, BUILD_PLAN.md, AGENTS.md, accepted ADRs and PHASE_STATUS.md. Inspect existing contracts.

Implement only Phase 2: PostgreSQL connection/session management; SQLAlchemy 2; Alembic; core schema; seeded demo users; authentication and server-side admin/analyst/support RBAC (FR-01); product catalog with stable external identifiers (FR-02); audit-event foundation; typed FastAPI contracts; route→service→repository boundaries; shared model-run lineage.

Migration sequencing is critical: create nullable model_runs.job_id without an FK in this phase. Do not create ingestion_jobs prematurely or add a reference to a table that does not yet exist; Phase 3 adds the FK. Do not implement ingestion, NLP, documents, RAG, analytics, support or Streamlit/frontend.

Test auth, role boundaries, duplicate identifiers, invalid/expired tokens, forbidden actions, migrations and database behavior. Never log credentials or tokens. Deliver migrations, APIs/services, seed data, docs, actual test report and changed-file list. Stop for approval.
```

---

## Prompt 3 — Source Ingestion, Data Quality, Idempotency and Shared Job Ledger

```text
Prerequisite: Phase 2 approved. Read Phase 3 in full, BUILD_PLAN.md, AGENTS.md, ADRs and PHASE_STATUS.md.

Implement CSV upload/schema validation; row validation and diagnostics; normalization while preserving original text; source/import provenance; stable record identities; idempotent imports and duplicate re-upload protection; review and support-ticket source records; PostgreSQL-authoritative ingestion_jobs ledger; Redis/RQ transport; job states, attempts, leases, recovery and bounded retries; DB-to-queue reconciliation; per-record outcomes; status/retry APIs. Add the model_runs.job_id FK now that ingestion_jobs exists, following the migration plan. Apply HTTP 409 to conflicting synchronous requests. For accepted CSV jobs, persist worker-detected source conflicts as row outcomes and keep processing other rows.

RQ IDs are transport identifiers, not business job IDs. ingestion_jobs is a shared ledger that later includes kind=evaluation, but evaluation jobs must not create ingestion_job_records, ingestion row counts or ingestion-only partial states. Preserve source records separately from predictions.

Test malformed files, invalid rows, duplicate files/records, worker interruption, queue unavailability, DB rollback, retries, idempotency, provenance and migration ordering. Do not implement NLP inference, document RAG, analytics, support approval or Streamlit/frontend. Deliver ingestion APIs/workers, schema, fixtures/generator as specified, docs, actual test report and changed-file list. Stop for approval.
```

---

## Prompt 4A — Standalone ABSA and Summarization Components

```text
Prerequisites: Relevant Phase 0 NLP decisions/contracts resolved and explicit developer approval for Phase 4A. Phase 3 is NOT a prerequisite, and the BiLSTM sequence-length mismatch does not block 4A. Read Phase 4A, ADRs and phase status if available.

Reuse finalized ABSA as documented in the build plan and NLP-014. The frozen summary contract uses Qwen via Ollama: reviews up to 15 words pass through without inference; longer reviews are abstractive. Return the original text with explicit status/provenance on Qwen failure. Keep FLAN disabled in production and defer candidate evaluation until all development phases are complete.

Keep provider selection outside traditional fallback algorithms. Load model artifacts lazily, reuse loaded instances, and do not download models or spaCy packages during import. Make provider/model/prompt/config versions, actual model used, fallback reason, latency, status and sanitized error details traceable. Configure Hugging Face caching via environment (e.g. `HF_HOME`) with Docker-compatible paths and no host-specific absolute paths. Pin model IDs/revisions before final reproducible evaluation. Do not silently switch providers or produce a success-shaped fallback on failure. Fine-tuning is deferred until after MVP.

No persistence, database, Redis/RQ, BiLSTM, AWS, retraining/fine-tuning or unrelated architecture work in 4A. Standard tests must not download models; mark model-heavy tests separately. Stop for review after 4A.

Phase 4A freezes ABSA implementation; independent quality evaluation belongs to Phase 8. Maintain separate training, validation and untouched human-labelled test sets when authorized labels exist; isolate exact/near-duplicate clusters across splits; select thresholds on validation only; distinguish human labels from rating-derived weak labels; report class support and suitable metrics, dataset hashes, seeds and environment. If independent human annotations are unavailable, publish the rubric and mark accuracy pending. A fixed Qwen seed aids comparison but does not promise byte-identical generation. Preserve existing ABSA regression evidence. The FLAN candidate evaluation remains deferred until all development phases are complete. Measure cold load, warm latency, throughput, model size, memory, LLM token usage, retries/fallback rates and operational complexity only when an authorized evaluation actually executes. No invented benchmark or cost results. Standard tests must not require network downloads or paid APIs; mark model-heavy integration tests explicitly and skip them when artifacts are unavailable.

Test the isolated components with provider/model mocks; stop for explicit approval before later subphases.
```

## Prompt 4B — BiLSTM Overall Sentiment and Resolver

```text
Requires explicit P4B approval. Begin by checking artifact/tokenizer trust and preprocessing compatibility, including the notebook (~320) vs app (150) length, padding/truncation and label mapping. Obtain developer acceptance of that contract before changing BiLSTM behavior. Avoid loading untrusted artifacts. Use binary BiLSTM positive/negative only; no retraining; no learned neutral; sigmoid is model_score unless calibrated. Implement pipeline positive/negative/mixed with a deterministic evidence-balance rule; exact rule remains DECISION REQUIRED DURING IMPLEMENTATION/EVALUATION. Preserve BiLSTM, ABSA and final-result provenance. Test boundary, consistency, compatibility, dominant/minor opposition, balanced evidence, ABSA failure and no aspects. Stop for review.
```

## Prompt 4C — NLP Persistence and Application Integration

```text
Requires completed and accepted Phase 3 data/jobs and Phase 4A components, plus completed and accepted Phase 4B or a developer-approved deferral with documented temporary behavior. Obtain separate 4C approval. Use the BUILD_PLAN versioned prediction, multi-span evidence and summary contracts. Track the logical pipeline independently from the actual model/provider. Integrate through Phase 3 jobs and typed FastAPI services. Test versioning, retries and source immutability. Stop for review.
```

---

## Prompt 5 — Knowledge Document Ingestion, Hybrid Retrieval and Grounded RAG

```text
Prerequisite: Phase 3 approved. Phase 4 is not a prerequisite unless an accepted ADR says otherwise. Read Phase 5 in full and verify Phase 3 job contracts.

Implement authorized PDF/DOCX/TXT upload with limits; safe parsing and explicit failures; chunking with document/page/section provenance; versioned approved embeddings; PostgreSQL/pgvector persistence; BOTH required pgvector semantic and PostgreSQL full-text retrieval; deterministic deduplicated candidate union; product/document/policy scope filters; persisted retrieval runs and selected evidence before generation; provider-neutral grounded generation; prompt-injection boundaries; citation validation against authorized hits and abstention for insufficient evidence.

RRF/reranking are optional only after measured improvement and ADR approval. No arbitrary URLs, document execution, cross-product leakage, fabricated citation IDs or provider calls in standard tests. Reuse Phase 3 job contracts. A vector-only mode does not meet final acceptance.

Test parsers, corrupt/oversized documents, chunk provenance, vector and lexical paths, filters, deduplication, prompt injection, fabricated citations, abstention, retries and provider timeouts. Do not implement review analytics, the full support state machine or Streamlit/frontend. Record provider/model, prompt version/hash, locally measured latency, provider-reported token counts (NULL if missing), status and sanitized errors for each outbound LLM call in `model_runs` (`run_granularity=llm_call`). Deliver document/retrieval APIs, migrations, tests, examples and limitations. Stop for approval.
```

---

## Prompt 6 — Review Search, SQL Analytics and Customer Intelligence

```text
Prerequisites: Phase 4C and Phase 5 completed and accepted. Read Phase 6 in full, accepted ADRs and API contracts.

Implement review search/filtering; allowlisted parameterized SQL analytics; counts, percentages, trends, comparisons and aspect metrics using open aspect keys and optional versioned categories; deterministic intent routing among SQL-only, retrieval-only and mixed questions; typed immutable metric results; review evidence citations linked to persisted retrieval runs; mixed SQL+RAG answers; traceability and explicit abstention.

SQL is authoritative for every number. Render metrics directly from typed fields. LLM prose may explain but must never generate, replace or alter metric values. Never execute arbitrary LLM-generated SQL or extract numbers from prose. Define denominators/time windows; represent zero/empty/unavailable values explicitly.

Test hand-calculated metrics, SQL injection, filters/roles, intent routing, incorrect numbers in LLM prose, citations, unsupported questions and provider-offline SQL-only requests. Do not implement support, evaluation or Streamlit/frontend features. Deliver APIs/services, query catalog, docs, actual tests and changed-file list. Stop for approval.
```

---

## Prompt 7 — Support Operations Copilot and Human Approval Workflow

```text
Prerequisites: Phase 2 auth/audit, Phase 3 ticket records and Phase 5 approved document retrieval/citation validation. Phase 6 is NOT a prerequisite. Read the complete Phase 7 plan and verify the required approvals.

Implement ticket intake/classification; stable product identification; read-only synthetic mock-order adapter; retrieval of applicable manuals, troubleshooting, warranty and return/refund policies; policy applicability checks; grounded draft generation and citation validation; human edit/approve/reject; immutable decisions and linked draft revisions; concurrency-safe transitions; audit and model-call lineage.

A draft is not a sent message. Never send messages or execute refunds/replacements. Human approval must apply to the exact current draft. Rejected drafts and decisions are immutable; regeneration creates a separate linked revision. Only the current eligible awaiting draft can be approved. At most one awaiting draft per ticket. Insufficient evidence or provider failure must not create an approval.

Test state transitions, policy/order mismatch, missing evidence, citations, revision immutability, concurrent approvals, stale/historical draft rejection, provider timeout traces and support with Phase 6 disabled. Do not add Streamlit pages in Phase 7. Deliver workflow APIs/services, mock adapter, tests and docs. Stop for approval.
```

---

## Prompt 8 — Evaluation, LLMOps, Traceability and Observability

```text
Prerequisites: Phases 4, 5, 6 and 7 approved. Read Phase 8 and all governing docs.

Implement the approved frozen/versioned suites for NLP regression, retrieval, grounded answers, SQL correctness and support safety. Include independent ABSA aspect and sentiment evaluation, Phase 6 answer coverage, ticket classification, policy applicability and support draft usefulness. Use small, versioned independently labeled sets where feasible; never use existing model predictions as ground truth. Where adjudicated human labels are unavailable, publish the rubric and mark that quality evaluation pending. Disclose unavailable BiLSTM training evidence. Include label provenance; deterministic scoring/regression gates; dataset/config/model/prompt hashes; persisted run history; evaluation APIs/artifacts; core structured logs and traceability.

Use Phase 3 Redis/RQ shared ledger with kind=evaluation. Create queued job and evaluation_runs row transactionally/reconcile enqueue. evaluation_runs.job_id is NOT NULL, UNIQUE and FK-linked to a real ingestion_jobs row; service validation must reject a linked job whose kind is not evaluation. Evaluation jobs create no ingestion_job_records, do not increment ingestion row counters and do not use ingestion-only partial state. Retry the whole suite, never fake import rows/counts.

Trace request→job→model run→provider call→prompt version/hash→retrieval/citation→decision. Each outbound LLM call attempt, including retries/failures, gets its own trace. Store provider-reported tokens when available (NULL otherwise), locally measured latency, provider/model, prompt version/hash, status and sanitized error. Optional Ragas/Langfuse/Prometheus/Grafana only after core metrics and approval.

Test formulas, job/run linkage, wrong-kind rejection, state/retry reconciliation, no ingestion row records, trace completeness, redaction, invalid citation regression and reproducibility. Do not create Streamlit UI before Phase 9. Do not invent scores. Deliver harness, fixtures, APIs, reports, docs and actual test results. Stop for approval.
```

---

## Prompt 9 — Streamlit Frontend and End-to-End Product Integration

```text
Prerequisites: backend contracts and Phase 8 evidence approved as specified in BUILD_PLAN.md. Read Phase 9, API contracts and all governance docs.

Implement the **single Streamlit Python frontend** in `frontend/app.py`, `pages/`, `components/`, `api_client/`, `tests/`: role-aware navigation and per-session FastAPI login/logout; product/catalog views; review upload/validation/job status; SQL-backed analytics; customer Q&A with citations/abstention; document upload/status/approval; ticket intake/detail; grounded draft editor with exact-text human edit/approve/reject confirmation and immutable revision history; audit timeline; evaluation/quality and operations views; typed/validated HTTP/JSON FastAPI client; loading/empty/error/pagination states; narrow-screen and keyboard-operable workflows. Built-in Streamlit forms/charts/tables/expanders are preferred over CSS or new UI frameworks.

**Frontend is presentation-only:** no direct PostgreSQL, Redis, file volume, domain service, model or LLM provider access. Use server-side Streamlit `st.session_state` for per-user API tokens; clear it on logout/expiry and never put credentials in URL, shared cache or logs. Backend remains authoritative for permissions, immutable typed SQL metrics and state transitions. Use explicit form submissions, idempotency keys and optimistic draft versions; do not let reruns repeat writes or let shared caches leak customer data. No fake metrics, approvals, speculative endpoints, React/Vite scaffolding or second frontend. Report contract gaps instead of silently changing APIs.

Test Streamlit UI/helpers with pytest and Streamlit AppTest where appropriate, typed API contracts with real FastAPI, session/login/logout isolation, rerun-safe POST/confirmation, SQL numbers displayed from typed fields despite misleading generated prose, citations, both E2E journeys, rejected-draft→new-revision history, 401/403/409/424/503 and network failures, keyboard operation and narrow viewport. Manually run all 11 browser demo walkthrough steps in BUILD_PLAN.md; do not treat AppTest as a substitute for browser verification. Deliver UI, tests, demo guide/assets, actual test report and changed-file list. Stop for approval.
```

---

## Prompt 10 — Deployment, Security Verification, Documentation and Portfolio Release

```text
Prerequisites: Phase 9 and Phase 8 approved; no unresolved critical security flaw. Read Phase 10 and all prior reports.

Verify clean-clone Docker Compose startup of the **single Streamlit frontend server**, FastAPI, RQ worker, PostgreSQL/pgvector and Redis; verify Streamlit→FastAPI internal HTTP/JSON, per-session credential isolation, migrations, seed data, health checks, persistent volumes, restart, backup/restore, full deterministic test/CI suite, dependency/secret/security scans, upload limits, RBAC, retrieval scoping and audit behavior. Verify provider configuration and offline tests. Perform a manually authorized real-provider smoke test using the selected Ollama or explicitly approved hosted provider; record actual model, trace and observed result. Do not require paid live access in CI.

Finalize README, architecture/ER/sequence diagrams, setup/API docs, data/model cards, evaluation report, limitations, security notes and runbook. AWS is optional and requires separate explicit permission, budget and security review.

Do not claim production readiness, unmeasured accuracy, ROI or performance. Use synthetic demo data. Do not deploy externally, commit, push, publish or incur cost without explicit permission. Verify complete customer-intelligence and support journeys. Deliver reproducible release docs, final reports, known limitations and changed-file list. Stop for developer sign-off.
```
---

# Universal Phase Completion Review Prompt

Use this after Codex finishes a phase. This is a review request, not permission to start the next phase.

```text
Review the currently authorized ReviewIQ phase. Do not modify files yet. Inspect the actual diff and repository state.

Compare implementation with the full phase specification and acceptance gate in BUILD_PLAN.md, AGENTS.md, accepted ADRs, active IMPLEMENTATION_PLAN.md and this prompt pack.

Report:
1. Each acceptance criterion as PASS, FAIL, NOT VERIFIED or BLOCKED.
2. Evidence for every PASS: file paths, tests and actual output.
3. Tests executed, not executed, failed or skipped.
4. Scope and architecture deviations.
5. Security, privacy, data-quality and failure-handling issues.
6. Database/API compatibility and migration risks.
7. Documentation/status accuracy.
8. Exact changed files and unrelated changes.
9. Required fixes before approval.
10. Recommendation: APPROVE, REQUEST CHANGES or BLOCK.

Do not claim approval. Only the developer can approve. Do not begin the next phase, commit, push or deploy.
```

## Universal rules

- One phase per authorization.
- `BUILD_PLAN.md` is the detailed specification; this file is the prompt collection.
- `AGENTS.md` governs persistent working behavior.
- Inspect the real repository before editing; never assume it is empty.
- Never modify the separate legacy NLP repository.
- No unapproved framework, dependency, service or architecture changes.
- No fabricated tests, metrics, data provenance or deployment claims.
- No secrets in code or logs.
- No arbitrary LLM-generated SQL.
- No automatic refunds, replacements or outbound messages.
- No commit, push, deployment, billing change or external side effect without explicit permission.
- Update `IMPLEMENTATION_PLAN.md`, `PHASE_STATUS.md`, `ARCHITECTURE_DECISIONS.md` and `TEST_REPORT.md` according to the master plan.
- Stop at each phase gate and wait for developer review and approval.
