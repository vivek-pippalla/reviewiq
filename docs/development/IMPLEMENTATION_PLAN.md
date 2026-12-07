# Phase 1 implementation plan

**Phase 1 completed and developer-approved on 2026-11-28.** This plan records the delivered scope. See [developer verification](../reports/TEST_REPORT.md#developer-verification) and [phase status](../reports/PHASE_STATUS.md).

1. **Runtime and layout.** Evaluate Python 3.11/3.12 against required dependencies and the Compose target. Keep the working 3.10 environment as fallback. Pin the supported runtime, dependencies and images. Use the existing root Flask/Compose files as legacy reference. Put the new foundation in `backend/` and use an explicit `compose.yaml` selection in run commands.
2. **API foundation.** Add the FastAPI app factory and lifespan, typed Pydantic settings, sanitized error envelope, structured logs and request ID propagation. Implement `GET /health/live` independent of dependencies and `GET /health/ready` with bounded PostgreSQL/Redis checks and 503 on dependency failure.
3. **Local services.** Wire API, one RQ worker, private PostgreSQL/pgvector and Redis, persistent volumes and service health checks. Verify pgvector availability. Keep business migrations for their owning phases. Use a dummy job to check worker startup, execution and graceful shutdown.
4. **Offline and CPU checks.** Persist model caches and document pre-staging and offline configuration. Verify cold startup with outbound access disabled, including the known tokenizer metadata lookup as applicable with authorized cached artifacts. Record limitations if artifacts are unavailable. Preserve ABSA inference. Bound worker concurrency and test RAM/latency for the foundation on the target i7-8665U/16 GB CPU-only laptop.
5. **Verification and handoff.** Add settings, redaction, request ID and health tests, Compose dependency failure and worker smoke checks, formatter/linter/type-check configuration and GitHub Actions CI. Record commands, actual results, skips and limitations in TEST_REPORT.md. Verify clean startup, stop/restart, health transitions, queue ping and secret hygiene.

Expected touchpoints include `backend/pyproject.toml`, `backend/app/`, `backend/tests/`, `compose.yaml`, Docker build configuration, `.env.example`, `.github/workflows/` and README run instructions. No business tables, auth, ingestion ledger, NLP integration, retrieval, Streamlit, AWS or deployment work. FR-17/FR-18 receive foundation coverage only.

Windows CMD test command from the repository root:

```cmd
cd backend
uv run --locked python -m pytest -q -rs --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp
```

Phase 1 publication succeeded on `main` at `3d99760` with the 17 approved files. Hosted CI passed, as confirmed by the developer. Remaining runtime checks are listed in TEST_REPORT.md.

## Phase 2 implementation plan

Developer authorized and approved completion of Phase 2 on 2026-11-28. The delivered scope is FR-01, FR-02 and the initial FR-15 audit foundation. See [independent developer verification](../reports/TEST_REPORT.md#phase-2-independent-developer-verification) and the local publication record.

1. Add a PostgreSQL SQLAlchemy engine and request-scoped sessions with bounded connection timeouts. Add an explicit Alembic upgrade/downgrade creating only users, products, audit events and model runs. Keep nullable `model_runs.job_id` without an FK. Add actor/retry FKs, lineage checks, and an append-only audit guard. Phase 3 owns the ingestion table and its FK.
2. Add typed `/api/v1/auth/login`, `/auth/me` and product list/create/PATCH contracts. Services enforce roles against current database state. Use Argon2id, signed short-lived JWTs with required claims, and Redis-backed login throttling. Require explicit local signing configuration. Redact credential and token values from errors and logs.
3. Provision seeded demo accounts with explicit operator opt-in and supplied passwords. Use the existing database configuration. Seed repeats preserve existing accounts; product changes and audit rows commit in the same transaction. Model runs are an internal persistence contract.
4. Verify real PostgreSQL migration round trips, seed repeatability, role boundaries and JWT failures, conflict and transaction behavior, audit persistence and model-run constraints. Run locked dependency checks, Ruff, mypy, Windows pytest with `--basetemp=D:\PROJECTS\reviewiq\.pytest_tmp`, and the Compose foundation smoke. Record observed results in TEST_REPORT.md.

The developer accepted the verified Phase 2 scope and Phase 1 regression evidence. Ingestion, NLP integration, documents, RAG, analytics, support and frontend work were outside scope. Phase 3 requires separate authorization.

Phase 2 publication succeeded and hosted CI passed at `c9ea1d56dc261ff48a0a69d0c139541133d2760e` on `main`, as confirmed by the developer.

## Phase 3 implementation plan

Developer explicitly authorized Phase 3. Deliver FR-03/04/05 and the ingestion portions of FR-12/17. Preserve Phases 1 and 2 and the existing publication exclusions.

1. Apply an explicit Alembic revision after `0001_core`. Create the PostgreSQL job and row ledgers, immutable review/ticket sources and a small request-key mapping for upload idempotency. Add the existing model-run job FK after the ledger exists. Reserve the evaluation kind without allowing evaluation row outcomes, counters, partial state or execution.
2. Validate UTF-8 CSV structure and fixed columns before persistence (10 MiB and 10,000 data rows). Store original bytes on an API/worker-only volume and source text in PostgreSQL. Use source-scoped uniqueness and normalize identifiers and dates. Define row error and conflict codes. Enforce existing upload roles and owner/admin job visibility. Support synchronous ticket intake and explicit 409 behavior.
3. Commit the upload before the first RQ enqueue attempt. Reconcile pending or abandoned jobs through the worker's maintenance pass. Use separate transport IDs, row-locked lease generations, batches, and at most three automatic attempts with exponential backoff and jitter. Retry eligible failed/rejected rows while retaining completed outcomes. Defer annotation reprocessing to its owning phase.
4. Test real PostgreSQL/Redis, the migration round trip, concurrent intake, dedupe, error paths, interruption and missing enqueue recovery. Use a single `scripts\validate_phase3.cmd` entry point for a disposable isolated run and record observed outcomes. No Phase 4 code or Git publication operations.

Implementation is complete and developer-approved on 2026-11-28. The earlier Codex run and independent developer run of the [one-command validator](../reports/TEST_REPORT.md#phase-3-verification) both passed; their timings are recorded separately. Raw uploads remain on the private volume; deleting an orphan file after an ambiguous commit or defining retention is separate operator work. Hard process termination mid-transaction remains unverified. Phase 3 publication and hosted CI passed at `9a5ec4a809ddd9d0a3819773a6179ba8b0529170`, developer confirmed. Only source ingestion runs in this phase.

## Phase 4A implementation plan

Developer explicitly reauthorized standalone Phase 4A on 2026-11-28. Preserve all 13 ABSA artifacts; reuse canonical ABSA unchanged. Replace legacy summary import-time loading with lazy FLAN-T5-small and a separate Qwen3.5:2b coordinator. Add typed bounded outputs, actual execution attempts, explicit failures, configurable inference and bounded in-memory reuse. Resolve Hugging Face snapshots to explicit local directories before loading to avoid Hub tokenizer metadata requests. Test providers with mocks; opt-in real execution must use pre-provisioned artifacts. Add one standalone Windows validator; do not start application services. Record observed results and unresolved model verification separately before review.



Phase 4A ABSA implementation remains pending developer review. `absa_component.Analyzer` is the evidence-aware Qwen primary/coordinator; `absa_with_llm.py` is its legacy dictionary adapter. It reuses canonical ABSA and its aggregate function unchanged. `nlp_runtime.prepare_absa` explicitly supplies locally loaded resources to the canonical singleton; this is an intentionally coupled runtime boundary, covered by tests, not a second ABSA algorithm or temporary tokenizer patch. Summarization is typed/lazy and follows the Qwen-only freeze with explicit passthrough/unavailable states; FLAN is retained but disabled automatically. The test report owns historical and current verification evidence. No P4B/4C authorization is implied.

Focused remediation delivered: primary ABSA evidence uses unique exact source alignment with missing/ambiguous quotes rejected. Historical summary experiments are retained in the test report. FLAN is pinned and locally provisioned under its publisher-declared Apache-2.0 model license, with per-file checksums; production code no longer invokes it automatically. No additional model selection, traditional ABSA changes or application integration is authorized. Future candidate fine-tuning/evaluation remains deferred until all development phases are complete.

## P4C fine-tuned summarization fallback (2026-11-30)

Developer-authorized integration of `vivek-pippalla1427/reviewiq-flan-t5-small` at revision `e2556293d612b3b5fb3cc1f1d6037649b0416a3e`. Reuse the existing Linux RQ worker, Transformers 4.57.3, CPU PyTorch, SentencePiece, Hugging Face cache mount and summary provenance boundary. Keep Qwen primary, short-review passthrough, lazy fallback loading/reuse, configurable disablement, immutable sources and existing result-version persistence. The summary behavior is versioned `summary-3`. Completion still requires developer review; no next phase is started.

## Phase 4B implementation plan

Developer authorized Phase 4B overall sentiment integration. Preserve existing DB schemas, ABSA/summarization logic, and legacy Flask `app.py`.

1. **Artifact trust & BiLSTM contract verification:** Verify SHA-256 hashes, `.keras` archive layer allowlist (`config.json` input shape `[None, 320]`, `Embedding` `input_dim=10000`, `Dense(1, sigmoid)`), and `tokenizer.pkl` pickle opcodes (`pickletools`) to enforce `SafeTokenizerUnpickler` allowlisting only the verified Keras `Tokenizer` class graph. Confirm the 320-token `post`-padded/truncated contract and `0=negative`/`1=positive` mapping from `Amazon_Reviews.ipynb`.
2. **FastAPI service & resolver (`backend/app/sentiment.py`):** Implement `BiLSTMPredictor` (lazy CPU-only loading, uncalibrated sigmoid `model_score`, binary threshold `0.5`), `resolve_overall_sentiment` (`evidence-balance-v1` with `minority_evidence_share >= 0.35`, binary fallback on ABSA failure/empty/non-polar output, explicit `unavailable` on BiLSTM failure), and `OverallSentimentService` wired lazily into `Settings`, `main.py` lifespan, and `routes.py` (`get_sentiment_service`).
3. **Validation & docs:** Run backend `ruff`, `mypy --strict`, focused mocked unit + FastAPI tests (`backend/tests/test_phase4b_sentiment.py`), plus Conda Python 3.10.19 real-artifact verification against `best_model.keras` and `tokenizer.pkl`. Record verified contract and test evidence in `BUILD_PLAN.md`, `ARCHITECTURE_DECISIONS.md`, `PHASE_STATUS.md`, and `TEST_REPORT.md`.


## Standalone Colab dataset notebook (2026-11-29)

User authorized only a one-time dataset-generation notebook, `notebooks/ReviewIQ_Dataset_Generator.ipynb`. Implemented 12 sections for Drive setup, strict input parsing, simple polarity/length sampling, Gemini/Groq batch generation, append-only resume, manual pilot inspection and final export. Provider-independent IDs preserve resume across provider changes. No backend, production summarizer, model training or phase integration changes. Local creation and validation used temporary tooling; the deliverable is the notebook alone.

## Phase 5 progress - 2026-11-30

Implemented the pinned lazy CPU embedding adapter and tokenizer-compatible deterministic page-aware chunker. At this point, the remaining authorized work was P5 document extraction, persistence, indexing, retrieval and validation. No P6 work was then authorized; Phase 6 was later approved, completed and accepted as recorded below.

## Phase 5 implemented baseline - 2026-11-30

Completed document_extract.py, document_work.py, document_api.py and knowledge.py, migration 0004_documents, and existing worker/job/API/Compose wiring. Reused the approved embeddings.py and document_chunks.py without changes. Added pypdf only for PDF extraction; DOCX uses bounded standard-library ZIP/XML parsing. API gets the existing torch/transformers versions for lazy query embeddings; indexing stays in the existing RQ worker. Document/index writes are atomic and lease-guarded, failed uploads retry through existing job endpoints, approval is admin-only, and source versions/chunks are retained. Retrieval persists the bounded vector/lexical union before generation; every outbound generation attempt gets a model_runs row. Focused validation and live evidence are in TEST_REPORT.md and P5_LIVE_EVIDENCE.json. P5 was accepted on 2026-12-01. P6 was subsequently authorized, implemented and accepted as recorded below.

## Phase 6 implementation - 2026-12-01

New modules: analytics.py (fixed SQL catalog and frozen DTOs), review_retrieval.py (indexing and persisted vector/lexical union), intelligence.py (explicit question grammar and isolated SQL/qualitative outputs). Migration 0005_review_search adds only a rebuildable review index with GIN/HNSW indexes. Existing reviews listing gains bound substring/aspect filters; existing authentication and pagination are reused. main.py registers the APIs. Existing worker module accepts `python -m app.worker index-reviews`; each invocation indexes at most 20 missing/stale reviews, atomically and idempotently, using the existing pinned embeddings/chunker and normalized mean of chunk vectors. Repeat until it reports zero. This explicit batch command does not yet automatically enqueue backfills after ingestion.

No dependencies, NLP algorithms, source records, Phase 5 document behavior, frontend, support, evaluation framework or training were changed. Database/runtime validation is recorded in TEST_REPORT.md. A frozen synthetic retrieval benchmark and measured baseline are now recorded in PHASE6_RETRIEVAL_BENCHMARK.md and its JSON artifact. The initial live mixed Ollama capture did not retain its returned answer; the later database-first qualitative verification below superseded that earlier gap. Phase 6 was accepted with documented limitations.


## Phase 6 qualitative redesign

Implemented version-matched evidence preparation after hybrid retrieval, bounded extractive selection with local qwen2.5:3b, deterministic references and explicit failure evidence. See the Phase 6 qualitative evidence contract in ARCHITECTURE_DECISIONS.md.

The developer accepted the redesign and its documented limitations on 2026-12-02. Phase 6 is complete. The [verification record](../reports/TEST_REPORT.md#phase-6-database-first-qualitative-verification) includes the focused tests and three live cases.

## Phase 8 evaluation items from Phase 6

- **Answer coverage.** Compare the themes in the displayed answer with human-reviewed themes in the consulted excerpts. In the headphone battery case, the selected quotes covered shutdowns and all-day charge. Afternoon charging and two-hour drain appeared only in the consulted reviews.
- **Upstream ABSA accuracy.** Compare persisted aspect and sentiment labels against independent human annotations of original review text, including reviews with multiple aspects or conflicting feedback. The Phase 6 fixture verified reuse of supplied labels. Accuracy on customer reviews remains open for Phase 8.

## Phase 7 implementation - 2026-12-02

Added app/support.py for deterministic classification, synthetic order lookup, scoped policy preparation, constrained Qwen drafting and human decisions. Reused ticket intake, auth, audit_events, model_runs, embeddings and approved P5 retrieval. Added atomic intake audit in ingestion_api.py and registered the support router in main.py. No Phase 6 service is called.

Migration 0006_support adds mock_orders, the ticket order FK, immutable linked support_actions and approvals with current-revision guards and one active awaiting draft. It branches from P5. Migration 0007_phase_merge combines the independent P6 and P7 branches. scripts/seed_mock_orders.py provides explicit synthetic insertion.

tests/test_phase7.py covers workflow, concurrent decision, rejected history, provider failure, revocation, fabricated content, order guards, isolated P7 migration and expired reservation recovery. The historical P3 migration test now checks absence of the order FK at 0002 and its presence at current head. See PHASE7_SUPPORT.md for API/UI contracts and limitations. Developer acceptance was granted on 2026-12-02. Phase 7 is complete.

## Phase 8 evaluation items from Phase 7

- **Classification accuracy.** Measure deterministic ticket categories against independently labeled support tickets. Report per-category precision, recall and confusion, especially ambiguous warranty, delivery and returns language.
- **Policy applicability accuracy.** Compare deterministic policy selection and order/date guards with human decisions on supported and unsupported cases. Include wrong-product, expired, missing and ambiguous orders.
- **Support draft usefulness.** Have support reviewers rate clarity, completeness, tone, usefulness and whether the draft preserves source-policy meaning. Track omitted relevant passages and unsafe implications separately.

## Phase 8 dataset and annotation policy

- **ABSA aspect and sentiment accuracy:** Evaluate aspect extraction and per-aspect sentiment against labels independently annotated from original review text. Existing predictions and the frozen ABSA regression history are not ground truth. The exact historical BiLSTM training subset remains unavailable; its training metrics stay unverified.
- **Phase 6 answer coverage:** Compare answer themes with independently reviewed themes in the consulted review excerpts. Record consulted, cited and omitted themes, not only citation membership.
- **Support classification and policy applicability:** Use versioned synthetic cases with expected labels derived from the published rubric, including ambiguous wording and order/evidence guards. Mark any set without independent human adjudication as synthetic and provisional.
- **Support draft usefulness:** Use a reviewer rubric for clarity, completeness, tone, usefulness and source-policy fidelity; track omitted relevant passages and unsafe implications separately. This subjective quality result remains pending until independent support reviewers label drafts.
- For every suite, publish dataset and configuration versions/hashes, sample counts, label source, adjudication status and limitations. Never treat outputs from the evaluated model or system as labels. If independent human labels are unavailable, report the evaluation as pending instead of emitting a score.

## Phase 8 implementation and validation - 2026-12-02

Implemented the frozen `core_regression_v1` fixture scorers, `evaluation_runs` migration, authenticated run-history/monitoring API, shared-ledger RQ worker and reconciliation path, core call-level metadata recording, prompt registry, rubric, model card and baseline artifacts. The authenticated API/RQ run persisted 48/48 deterministic checks, including 12 PostgreSQL SQL checks. Its job/run IDs, hashes, metrics and environment are recorded in the Phase 8 baseline report.

Verification passed for all 14 focused tests with disposable PostgreSQL/Redis, scoped Ruff lint/format checks and the backend mypy command. One authenticated API submission ran through Redis/RQ and persisted 48/48 deterministic checks; migration/link constraints, failure/retry mirroring, trace persistence/redaction, invalid citation detection and the no-ingestion-row invariant passed. The test database was dropped after the evidence was captured. Human quality assessments remain pending as described above. Developer acceptance is the remaining phase gate. See [the baseline](../reports/PHASE8_BASELINE.md) and [actual test record](../reports/TEST_REPORT.md#phase-8-implementation-and-verification---2026-12-02).

## P10B–D release verification, 2026-12-06

Exercise logical recovery first on two isolated projects. Apply only verified release fixes, rerun deterministic and service-backed checks, then consolidate operator instructions, diagrams, cards and demonstration evidence. The developer authorized these three stages together and accepted P10A. P10E remains outside this execution. [Consolidated outcomes](../reports/RELEASE_REVIEW.md)
