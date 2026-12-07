# ReviewIQ Phase Status

## Final Phase 10 decision — 2026-12-07

**P10C: CONDITIONALLY ACCEPTED by the developer** for a local-only, synthetic-data portfolio demonstration. The developer explicitly accepts the documented residual SQLite and libxml2 risks, incomplete high-severity reachability assessment and CPU Torch wheel-audit limitation. All advisories remain recorded in [RELEASE_ADVISORIES.json](RELEASE_ADVISORIES.json); this is not production security clearance.

**P10E: conditional local demonstration acceptance.** Previously verified setup, recovery, model inference, frontend journeys, documentation and security evidence was reused. Full independent reproducibility remains **PENDING** until another operator follows the README on a separately provisioned Windows environment. Hosted CI on this uncommitted candidate, independent model-quality assessment and redistribution rights remain unverified. No production-readiness or publication claim is approved. Git review found no staged files and no whitespace errors; no commit or push occurred. See the [final release review](RELEASE_REVIEW.md#developer-decision--7-december-2026).

## Historical P10C pre-sign-off review — 2026-12-07

P10A, P10B and P10D are **developer-accepted**. Authorized P10C remediation is implemented and verified; recommendation remains **HOLD pending developer acceptance of explicit residual OS risks**. P10E remains **HOLD**, with no formal release closure performed.

Compatible base/runtime updates were built and scanned. OS matches fell from **477 high / 36 critical to 325 high / 9 critical**; audited application Python findings are zero, with the CPU-wheel audit limitation explicit. All five services were healthy. Real offline CPU MiniLM, DeBERTa and BiLSTM inference passed with unchanged artifacts. All 134 backend tests passed across the main run and focused reruns; frontend 18/18, lint, formatting and strict typing passed. Initial harness/setup errors are retained in [fresh test evidence](TEST_REPORT.md#p10c-final-remediation-verification--2026-12-07).

Remaining developer checklist:

- [ ] Review and explicitly accept the documented residual OS risk, or keep P10C on HOLD pending vendor fixes; no blanket local-application waiver is proposed.
- [ ] Only after that decision, separately authorize P10E/final release sign-off. No commit, push or deployment has occurred.

See [release assessment](RELEASE_REVIEW.md#p10c-remediation-update--7-december-2026) and [per-advisory inventory](RELEASE_ADVISORIES.json). Historical entries below remain evidence of earlier decisions, not the current gate status.

**Status source:** This file is authoritative for explicit phase approvals and blockers. Decision records in `BUILD_PLAN.md` or `ARCHITECTURE_DECISIONS.md` do not, by themselves, authorize implementation. Only phases/subphases explicitly marked approved here may be implemented, and only within their listed scope. Unresolved evidence does not block independent work unless it is a stated prerequisite.

**Last updated:** 2026-12-07

| Phase | Status | Approval / blockers |
|---|---|---|
| Phase 0 — Discovery and architecture | **COMPLETE / DEVELOPER APPROVED** | Developer signed off on 2026-11-28, accepting the [audit limitations and licensing conditions](../ai/legacy_nlp_audit.md) and [FR traceability](../product/requirements.md). Unresolved rights and artifact evidence still gate affected reuse. |
| Phase 1 — Application foundation | **COMPLETE / DEVELOPER APPROVED** | GitHub push to `main`: SUCCESS at `3d99760` (17 approved files). Hosted CI: PASS, developer confirmed. Remaining runtime checks are in [TEST_REPORT.md](TEST_REPORT.md). |
| Phase 2 — Database architecture and backend core | **COMPLETE / DEVELOPER APPROVED** | Developer confirmed publication of `c9ea1d56dc261ff48a0a69d0c139541133d2760e` on `main` and hosted CI PASS. Interactive demo provisioning remains outstanding. |
| Phase 3 — Customer data ingestion | **COMPLETE / DEVELOPER APPROVED** | Developer approved completion on 2026-11-28 after independent Windows validation: 12 passed, no skips, all four Compose services healthy, migration `0002_ingestion (head)`, and worker smoke passed. See [verification](TEST_REPORT.md#phase-3-verification). Phase 3 publication and hosted CI passed, developer confirmed, at `9a5ec4a809ddd9d0a3819773a6179ba8b0529170`. Hosted CI is distinct from independent live integration verification. |
| Phase 4A - NLP components | **COMPLETE / DEVELOPER APPROVED** | Developer explicitly accepted the implementation and frozen summarization contract on 2026-11-29. Existing quality limitations and skipped opt-in tests remain documented for P8. A fine-tuned FLAN fallback was separately authorized on 2026-11-30 for integration within P4C; Qwen remains primary. |
| Phase 4B — BiLSTM and overall resolver | **COMPLETE / DEVELOPER APPROVED** | Developer accepted P4B decisions on 2026-11-29: 320-token `post`-padded/truncated BiLSTM contract (`0=negative`, `1=positive`, raw uncalibrated `model_score`), `evidence-balance-v1` (`minority_evidence_share >= 0.35`) as a configurable MVP heuristic to be evaluated in P8, and independent BiLSTM/ABSA/final provenance. FastAPI service injection (`app.state.sentiment_service`, `get_sentiment_service`) is implemented; end-to-end route/workflow consumption belongs to P4C. Explicit P4C dependency: the separate FastAPI environment (`backend/pyproject.toml`) currently lacks TensorFlow, so actual backend inference requires an approved runtime dependency strategy. Dataset rights and held-out evaluation remain open (P8/P10). |
| Phase 4C - NLP application integration | **COMPLETE / DEVELOPER APPROVED** | Developer explicitly accepted P4C on 2026-11-30 based on the recorded implementation and end-to-end evidence. Compose validation used ABSA and BiLSTM fixtures; summarization quality remains for P8; some legacy NLP files remain ignored pending publication clearance. See [test evidence](TEST_REPORT.md#2026-11-30-fine-tuned-flan-fallback-integration). |
| Phase 5 - Knowledge document ingestion and basic RAG | **COMPLETE / DEVELOPER APPROVED (2026-12-01)** | Developer accepted P5 after reviewing the recorded focused and live evidence. Limitations: no OCR; DOCX/TXT page numbers are unavailable; citation validity does not guarantee semantic correctness; broader quality evaluation remains deferred to P8. See [test report](TEST_REPORT.md#phase-5-document-ingestion-and-grounded-rag) and [live evidence](P5_LIVE_EVIDENCE.json). |
| Phase 6 - Customer intelligence and hybrid review retrieval | **COMPLETE / DEVELOPER APPROVED (2026-12-02)** | Developer accepted the redesigned extractive answer architecture and its documented limitations. See [validation evidence](TEST_REPORT.md#phase-6-database-first-qualitative-verification) and [Phase 8 evaluation items](../development/IMPLEMENTATION_PLAN.md#phase-8-evaluation-items-from-phase-6). |
| Phase 7 - Support operations copilot | **COMPLETE / DEVELOPER APPROVED (2026-12-02)** | Developer accepted the support workflow and documented limitations. Validation evidence and Phase 8 evaluation items are recorded in [TEST_REPORT.md](TEST_REPORT.md#phase-7-support-verification---2026-12-02) and [IMPLEMENTATION_PLAN.md](../development/IMPLEMENTATION_PLAN.md#phase-8-evaluation-items-from-phase-7). |
| Phase 8 - Evaluation, LLMOps and observability | **COMPLETE / DEVELOPER APPROVED (2026-12-02)** | Developer accepted the technical implementation and documented evaluation limitations on 2026-12-02 after the focused suite passed against disposable PostgreSQL/Redis and an authenticated API/RQ run persisted 48/48 deterministic checks. Independent human quality assessments remain pending as recorded below. |
| Phase 9 - Frontend and end-to-end integration | **ACCEPT (2026-12-04)** | Developer confirmed the remaining manual browser checks. Full locked strict mypy, Ruff and the default test gates passed. See [final acceptance evidence](TEST_REPORT.md#final-phase-9-acceptance-evidence-2026-12-04). |

## Phase 9 verification in progress — 2026-12-03

The developer authorized resuming verification of the existing frontend. Support revision handling, Evaluation, Operations, session expiry, keyboard operation, narrow layout and the final complete walkthrough remain open. Developer acceptance is pending.

## Phase 4A approved scope

Summarization freeze: Qwen `qwen3.5:2b` via Ollama is primary; reviews of 15 words or fewer pass through unchanged without inference; longer reviews use abstractive generation. On Qwen failure or unusable output, return the original review with explicit status and provenance. FLAN-T5-small remains the selected future fine-tuning candidate but is disabled in production. Fine-tuning/evaluation is postponed until all development phases are complete. ABSA and overall sentiment remain independent. (At the time of the Phase 4A freeze, P4B remained blocked; P4B was subsequently approved on 2026-11-29.)

### ABSA

- Primary: `qwen3.5:2b` via Ollama.
- Fallback: `yangheng/deberta-v3-base-absa-v1.1`.
- Typed ABSA contracts, aspect normalization, evidence representation, positive/negative/neutral/mixed labels, internal unknown/abstention, deterministic mixed aggregation, schema validation, lazy loading, configurable inference parameters, component-specific fallback behavior, provenance, and focused tests.

### Summarization

- Primary: `qwen3.5:2b` via Ollama.
- Future fine-tuning candidate: `google/flan-t5-small`, retained but disabled in production.
- Typed summary contracts, configurable Qwen inference, short-review passthrough, abstractive output validation, explicit unavailable/passthrough status and provenance, and focused tests.

## Approval semantics

- Phases 0 through 3 and Phase 4B completion are developer-approved. Phase 4A completion and its frozen summarization contract are explicitly developer-approved on 2026-11-29, with quality limitations deferred to P8.
- Open Phase 0 evidence gates affected reuse and applicable phase prerequisites.
- Phase 4C was explicitly accepted by the developer on 2026-11-30, with its fixture, P8 evaluation, and publication-clearance limitations retained below and in the test report. The prior Conda/Windows runtime blockers are historical.
- Phase 5 implementation was authorized on 2026-11-30 and accepted by the developer on 2026-12-01. At that point P6 remained unapproved and unstarted; it was later authorized, implemented and developer-approved on 2026-12-02 as recorded below.
- Approval does not mean implementation is complete or validated. Record completion, tests, blockers and subsequent approvals separately when work occurs.

## Developer-approved ABSA consolidation � 2026-11-28
ADR NLP-014 adopts v6 in canonical absa.py as the sole traditional fallback; Qwen remains primary. Consolidation and regression validation COMPLETE: developer verified 37 tests plus 3 subtests, 20/20 predictions, exact v6 prediction/evidence/metric parity, and 100% valid offsets. Previous traditional versions are retired. ABSA development is closed except actual integration defects. Further ABSA experimentation is frozen. The independent-generalization-evaluation deferral recorded here was superseded for evaluation planning by the Phase 8 authorization below; it does not authorize training, model changes, or reuse of restricted data.

The approved cleanup and post-cleanup parity check are complete. The rerun passed 37 tests and 3 subtests and produced all 20 predictions with exact parity. See the local ABSA history (`evaluation/absa_history.md`) for the offline tokenizer setup and retained evidence.

## Outstanding legacy evidence

- The [Phase 0 audit](../ai/legacy_nlp_audit.md) records the unavailable sample, unreproduced metrics and licensing conditions. P4B owns artifact trust and preprocessing compatibility before changing BiLSTM behavior.


Phase 4A standalone summarization explicitly reauthorized on 2026-11-28. See IMPLEMENTATION_PLAN.md. No authorization for Phase 4B or 4C is implied.

## P4C runtime compatibility check ? 2026-11-29

P4A acceptance and P4C implementation are explicitly approved. The developer approved reusing the Phase 3 RQ worker in Conda `project` provided compatibility/connectivity succeeds. Read-only checks found TensorFlow 2.20.0 and Pydantic 2.12.5 installed, but RQ, Redis client, SQLAlchemy, psycopg, pydantic-settings and FastAPI absent. `os.fork` is unavailable in native Windows; the existing `IngestionWorker(Worker)` inherits the installed backend RQ implementation that calls `os.fork`. Installing missing dependencies alone cannot make this worker run on Windows. RQ's installed source includes `SpawnWorker`; the subsequent focused Windows check below rejects it for the locked version because timeout, monitoring and forced-stop operations still require Unix primitives. No worker strategy was silently changed.

TCP checks: localhost:5432 reachable (service identity/authentication not established); localhost:6379, :55432 and :56379 unreachable. Default Compose exposes neither PostgreSQL nor Redis; the existing Phase 2 override exposes 55432/56379 only for disposable verification. A host worker also needs access to the same upload files as the API. No dependency installation, service startup, schema change, model inference or integration implementation was performed. Existing P3/P4A/P4B evidence was reused.

The future fine-tuned FLAN checkpoint is not a P4C prerequisite. It remains disabled until supplied and explicitly approved; Qwen failure retains original-review unavailable behavior.

## P4C Windows SpawnWorker investigation ? 2026-11-29

The developer authorized focused investigation and adoption only if validation succeeds. Installed backend RQ is 2.3.3, matching the backend dependency declaration. Its `SpawnWorker` changes child creation but retains Unix lifecycle requirements: the generated child calls `os.setpgrp`; inherited monitoring calls `os.wait4`; inherited forced termination calls `os.killpg`; inherited `UnixSignalDeathPenalty` requires `SIGALRM`. Native Windows probes reproduced AttributeError for timeout setup, child monitoring and forced shutdown. Consequently this version cannot satisfy the required isolation/timeout/shutdown contract on native Windows. It was not adopted, and SimpleWorker was not substituted. Live retry/recovery and TensorFlow-in-child validation are blocked by this prerequisite.

Docker context inspection outside the sandbox confirmed the configured desktop-linux engine pipe is unavailable. Redis ports 6379/56379 and the test PostgreSQL port 55432 were unreachable; localhost:5432 accepted TCP, but database identity and authentication were not established. After Docker Desktop's Linux engine is started, the existing infrastructure can be started with `docker compose --env-file .env.phase1 -f compose.yaml up -d postgres redis`. This default configuration exposes neither database nor Redis to the host. API and the existing Linux worker share `upload_data:/var/lib/reviewiq/uploads`; a native host worker does not automatically have that access.

All eleven declared backend production dependencies are absent from Conda project. TensorFlow 2.20.0 is present and declares Python >=3.9, so Python 3.10 itself is not the identified blocker. No installation/resolution was performed after establishing the worker incompatibility; joint dependency compatibility is not claimed.

Smallest proposed alternative, not yet approved: equip the existing Linux Compose worker with the required NLP dependencies and pre-existing model assets, preserving the same worker entry point, RQ queue, database ledger and shared upload volume. This requires Linux artifact/runtime compatibility validation; it does not imply that Windows Conda packages can be reused as Linux binaries. No new service, queue, or inference API is proposed. P4C remains authorized but incomplete and runtime-blocked.

## P4C Linux runtime authorization - 2026-11-29

The developer confirmed Docker Desktop Linux is running and explicitly authorized validation of the existing Compose worker, followed by P4C with necessary NLP dependencies and model mounts. This supersedes the native Windows runtime proposal; no new service, queue, or worker architecture is introduced. The standard RQ Worker, reviewiq queue, PostgreSQL job ledger and shared upload_data volume are retained. P4A remains accepted with its quality limitations and skipped opt-in checks deferred to P8. FLAN remains disabled and is not a prerequisite. P5 is not started.

## Fine-tuned summarization fallback authorization - 2026-11-30

The developer authorized the public checkpoint `vivek-pippalla1427/reviewiq-flan-t5-small` as an optional CPU fallback through the existing P4C worker. The pinned repository revision is `e2556293d612b3b5fb3cc1f1d6037649b0416a3e`. Qwen `qwen3.5:2b` remains primary; reviews of 15 words or fewer bypass both providers. The fallback can be disabled with `REVIEWIQ_SUMMARY_FLAN_ENABLED=false`. The effective summary component version is `summary-3`; existing predictions remain immutable and newly requested results continue to use the existing pipeline/result version fields. At the time of this entry, P4C implementation was awaiting developer review; the later acceptance is recorded below. No P5 work was authorized by this fallback decision.

## P4C end-to-end verification - 2026-11-30

An isolated Compose validation ran through FastAPI, the Phase 3 RQ queue and Linux worker, the NLP pipeline, and PostgreSQL. With Qwen pointed at an unavailable local endpoint, the actual fine-tuned FLAN checkpoint inferred on CPU and persisted successful fallback provenance at revision `e2556293d612b3b5fb3cc1f1d6037649b0416a3e`. The job completed with one prediction and one summary at `summary-3`; source text stayed unchanged. Redelivering the succeeded RQ job added no rows. Existing ABSA/BiLSTM fixture checkpoints were used; their real inference was not repeated. Summarization quality requires further evaluation in P8, and some legacy NLP source files remain ignored pending publication clearance. Full evidence and the fixture correction are in [TEST_REPORT.md](TEST_REPORT.md#2026-11-30-fine-tuned-flan-fallback-integration).

## Phase 4C acceptance - 2026-11-30

The developer explicitly accepted Phase 4C based on its completed implementation and recorded validation evidence. P4C is **COMPLETE / DEVELOPER APPROVED**. Acceptance preserves these limitations: end-to-end validation used fixtures for ABSA and BiLSTM; summarization quality evaluation remains in P8; and some legacy NLP source files remain ignored pending publication clearance. Phase 5 remains unapproved and unstarted.

## P5 embedding authorization and progress - 2026-11-30

The developer approved MiniLM acquisition and adapter implementation. The prior missing-adapter blocker is resolved: the pinned adapter passed actual 384-dimensional CPU inference. P5 remains authorized and incomplete. The next contract issue is the checkpoint's 256-token sentence limit versus the documented 300-500-token chunk baseline; see TEST_REPORT.md. No P6 authorization is implied.

## P5 chunking adjustment implemented - 2026-11-30

Developer explicitly resolved the chunking contract: approximately 200-220 tokens including special tokens, 32-token overlap, maximum 256 tokens using the pinned MiniLM tokenizer. The standalone deterministic page-aware chunker and four focused tests are implemented and passed; the previous chunk-size blocker is resolved. P5 remains authorized and incomplete, with document ingestion, indexing/retrieval, approval, grounded generation and full P5 validation still outstanding. No additional approval is required for continuing that authorized scope.

## Phase 5 implementation and validation - 2026-11-30

**IMPLEMENTED / VALIDATED / DEVELOPER REVIEW PENDING.** Added document extraction, versioned PostgreSQL persistence, HNSW/GIN indexes, admin approval/revocation, scoped vector+FTS union retrieval, persisted evidence and grounded generation/citation validation on the existing API/RQ/storage infrastructure. Sixteen new focused unit cases and three database-backed P5 integration cases passed; targeted Ruff/format and mypy passed. A real authenticated API -> RQ -> Linux worker -> cached MiniLM -> PostgreSQL -> approval/retrieval -> Qwen workflow produced a cited supported answer and an unsupported-question abstention. Source immutability, dimensions/provenance and duplicate delivery were verified. See TEST_REPORT.md and P5_LIVE_EVIDENCE.json.

No current runtime blocker remains. Docker's initially missing engine was restored through the existing installation. Limitations remain: no OCR, page numbers unavailable for DOCX/TXT, English-first retrieval and no semantic-entailment guarantee from citation membership checks. No quality benchmark or previously accepted phase tests were repeated. P5 acceptance requires developer review; P6 remains unauthorized.

## Phase 6 implementation - 2026-12-01

Developer authorized implementation in the current session following accepted P4C/P5 and passing hosted CI. Implementation is in progress / developer review required; this entry does not mark P6 completed or accepted.

Added fixed overview/aspect/trend/product-comparison SQL catalog, immutable filter/metric DTOs, role-guarded review search, review vector/lexical retrieval with persisted runs, a bounded worker indexing command, deterministic question grammar and SQL-plus-review explanation orchestration. Uses existing single-demo-organization admin/analyst access; there is no tenant identifier in the accepted schema. Do not claim multi-tenant isolation.

Pending before completion: execute PostgreSQL migration/query/retrieval integration cases, record baseline Recall@5/MRR@10, verify live indexing and explanation/citation flow, and developer review. See TEST_REPORT.md for actual checks and limitations.

## Phase 6 integration follow-up - 2026-12-01

Five previously skipped PostgreSQL integration cases now PASS against disposable databases migrated through 0005_review_search. Actual cached-model indexing, idempotent reindex, vector/lexical/union scope and persisted evidence verified. SQL-only offline-provider path verified. Fixed directly demonstrated missing prompt_hash on intelligence model runs; new database regression passed. Actual Ollama mixed request abstained on minimal fixtures while preserving SQL metrics; successful cited actual-provider explanation and retrieval benchmark remain unverified. See TEST_REPORT.md. No completion/acceptance is declared; developer approval pending.

## Phase 6 final acceptance review — 2026-12-01

**IMPLEMENTED; benchmark recorded; developer acceptance HOLD pending live response evidence.** The missing baseline runner and relevance fixture are now supplied in `backend/scripts/phase6_retrieval_benchmark.py` and `backend/scripts/phase6_benchmark_fixture.json`. A real PostgreSQL 16.10/pgvector 0.8.0 run indexed the 10-review frozen corpus using pinned MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. Mean Recall@5 / MRR@10 were vector `1.00 / 1.00`, PostgreSQL FTS `0.25 / 0.25`, deterministic union `1.00 / 1.00`; all methods had zero product-filter violations and duplicates, and repeated union results were stable. The four-query synthetic set is descriptive only; FTS's low score is recorded without changing retrieval behavior or introducing RRF/reranking.

One real Qwen `qwen3.5:2b` mixed request ran against four persisted scoped hits and wrote provider/model/prompt hash and retrieval-run lineage. A benchmark-harness metadata error occurred after the API response returned and before that response could be saved. No second LLM call was made. Returned text/citations and exact response metric fields therefore remain NOT VERIFIED; the candidate hit IDs and successful model-run status do not establish the response's citation set or whether the model abstained. Existing unit/database evidence still verifies SQL metric authority, persisted citation membership, unsupported-intent refusal and pre-generation abstention. See the final acceptance table and benchmark artifact in `TEST_REPORT.md`.

No application/schema or Phase 4C/5 behavior changed during the acceptance review. Focused Ruff checks and the benchmark completed; no full suite was repeated. Phase 6 is not marked accepted. Developer review remains required before Phase 7.

The following Phase 6 diagnostic entries record intermediate HOLD findings from earlier on 2026-12-02. They were superseded by the final database-first verification and developer approval recorded below.

## Phase 6 live-response capture follow-up - 2026-12-02

The benchmark runner now has a live-only mode and writes the returned API body atomically immediately after the mixed request, before later evidence/report assembly. Ruff check and format pass. One live mixed request was made against disposable PostgreSQL with local `qwen3.5:2b`; its model-run trace is `succeeded` and its retrieval run has four persisted candidate hits. The returned API body was still absent from the artifact, so generated answer/status, response citations, and response metric fields are unverified. The code fix was made afterward and was not live-retried because the authorization was exactly one request. See [TEST_REPORT.md](TEST_REPORT.md#phase-6-live-response-capture-follow-up---2026-12-02) and [PHASE6_LIVE_RESPONSE.json](PHASE6_LIVE_RESPONSE.json). Phase 6 remains on HOLD; no Phase 7 work is authorized.

## Phase 6 diagnostic outcome - 2026-12-02
HOLD. Raw provider capture confirms a completed model-authored abstention despite four relevant excerpts. HTTP/SQL remain correct. Root reason for model decision is not established; diagnostic tests encountered host temporary-directory permission errors before execution. See TEST_REPORT.md and PHASE6_RAW_OLLAMA_DIAGNOSTIC.json. No further phase authorized.

## Phase 6 aspect-context follow-up - 2026-12-02
Added typed aspect to generation context. Six targeted tests pass. Single live request still abstained despite explicit battery aspect and four hits; raw Ollama output completed normally with insufficient_evidence, empty answer/citations. SQL metrics remain correct. Phase 6 HOLD; see TEST_REPORT.md and PHASE6_RAW_OLLAMA_ASPECT_DIAGNOSTIC.json.

## Phase 6 alternate-model diagnostic - 2026-12-02
Qwen2.5:3b produced a supported-looking answer and returned only persisted citation IDs, but it misclassified a negative review and stated counts despite prompt restrictions. SQL remained 4/3/75. Diagnostic model trace labels qwen3.5 due hardcoded application provenance; raw request confirms qwen2.5. Phase 6 remains HOLD. See TEST_REPORT.md and PHASE6_RAW_OLLAMA_QWEN25_DIAGNOSTIC.json.


## Phase 6 database-first qualitative verification

Technical verification PASS for the authorized extractive design. Three real model calls returned grounded representative quotations, valid references and correct SQL fields. Full evidence and coverage limits are in TEST_REPORT.md and phase6_redesign/. The developer accepted Phase 6 on 2026-12-02, including representative answer coverage and reliance on upstream aspect sentiment labels.

## Phase 7 implementation and verification - 2026-12-02

Developer authorized implementation in the attached Phase 7 criteria and accompanying simplicity-first instructions. Implemented the support API and immutable action/approval ledger. At this intermediate entry, developer acceptance was pending; it was granted on 2026-12-02 as recorded in the Phase 7 approval and status table.

The bounded live workflow returned grounded policy/troubleshooting excerpts and preserved rejection history through regeneration. The test harness submitted authenticated decision requests. At this intermediate report, developer acceptance of the approval gate was outstanding; it was granted later on 2026-12-02 as recorded in the status table above. See TEST_REPORT.md and ../development/PHASE7_SUPPORT.md for actual results and conservative editing/policy limitations.

## Phase 8 implementation authorization - 2026-12-02

The developer's current-session instruction authorizes Phase 8 implementation following approved Phases 4C, 5, 6 and 7. Implement the frozen/versioned offline evaluation and shared-ledger job/run contract, deterministic gates, core traces/monitoring, and the requested evaluation coverage amendments. Independent ABSA accuracy, Phase 6 answer coverage, and support draft usefulness must remain explicitly pending wherever independently adjudicated human labels are unavailable; no model predictions may become gold labels. Do not train models, download weights, add external judges/observability vendors, or begin Phase 9. Record actual results and stop for separate developer acceptance.

## Phase 8 implementation, verification and acceptance - 2026-12-02

Implemented the single frozen `core_regression_v1` scorer suite, PostgreSQL `evaluation_runs` migration, authenticated submission/history/monitoring APIs, and whole-suite Redis/RQ execution through the shared `kind=evaluation` ledger. Added synthetic support/citation/SQL fixtures, reused the saved Phase 6 retrieval and answer evidence, and recorded the label rubric, model card, baseline scorer outputs and a clearly marked mocked trace contract example. Provider call paths record provider/model, prompt version/hash, provider-reported token usage when present, local latency, status and sanitized errors.

Verification: all 14 focused Phase 8 tests passed with no skips. An authenticated POST created job `99b6970a-c814-4dd2-8e1f-a12f777e2061` and run `24caf15a-6630-4139-a740-f5e2c10f4d34`; Redis/RQ execution succeeded with 48/48 checks and zero failures. Tests verified required/unique job linkage, wrong-kind rejection, duplicate submission conflict, no ingestion counters/records, retry and terminal failure reconciliation, provider trace fields/redaction, and invalid-citation failure detection. Repository-wide Ruff lint/format checks and mypy passed; the four prior formatting findings were fixed with formatting-only changes. The integration database was disposable and dropped after verification. The developer accepted the Phase 8 technical implementation and its documented limitations on 2026-12-02. Independent ABSA aspect/sentiment accuracy, ticket/policy accuracy, answer-theme adjudication, support draft usefulness, overall sentiment and summarization quality remain pending where independently annotated human evidence is unavailable. See [PHASE8_BASELINE.md](PHASE8_BASELINE.md), [MODEL_CARD.md](../ai/MODEL_CARD.md), and [TEST_REPORT.md](TEST_REPORT.md#phase-8-implementation-and-verification---2026-12-02).

Phase 9 support follow-up on 2026-12-03 corrected missing framing guidance and generic edit error reporting. Four focused regressions pass. Blank optional external ticket ID failure remains unresolved pending a captured failing payload. Manual acceptance and final walkthrough remain pending.

Phase 9 evaluation packaging follow-up on 2026-12-03 resolved missing frozen retrieval fixtures in both images. Both rebuilt services are healthy and their runtime suite descriptors match the workspace hashes. Ready for developer manual evaluation submission. Phase 9 acceptance remains pending.

Phase 9 final verification on 2026-12-03: developer reports all seven pages and required manual support, evaluation, operations, keyboard and narrow viewport journeys passed. Focused regressions passed for approval response/replay, blank optional ticket ID, error codes, citation preservation and JWT validation. All 10 disposable demo reviews were indexed using the existing bounded worker command. The frontend still has no indexing enqueue/status operation, no global audit-event browsing API, and no intentionally failing evaluation fixture in its UI. These gaps are explicit in TEST_REPORT.md and DEMO_GUIDE.md. Phase 9 remains HOLD until the developer resolves those original prompt criteria. No Phase 10 work began.


## Phase 9 acceptance gaps implemented ? 2026-12-03

The previously identified review indexing, global audit browsing and failed evaluation demonstration gaps are implemented. A new additive migration adds the bounded `review_index` ledger kind and result count. API and worker images were rebuilt in the existing disposable project with named volumes preserved; the migration applied successfully, and both container suite descriptors retain the frozen core hashes.

Three new PostgreSQL-backed focused tests pass: indexing enqueue/duplicate prevention/worker count/cited retrieval, admin-only filtered and redacted audit listing, and persisted controlled evaluation failure separate from `core_regression_v1`. Repository Ruff lint and formatting pass. Prior Phase 9 security/session/error-code evidence remains recorded in TEST_REPORT.md.

**Status: HOLD.** The actual new Streamlit screens have not been browser-verified and no new screenshots have been captured because Computer Use initialization failed with `OS error 2`. The existing 14 screenshots remain unchanged. The required mypy gate also remains unresolved: available local environments are incomplete or have the Python-target/NumPy-stub mismatch and existing typing failures documented in TEST_REPORT.md. No Phase 10 work began; no commit or push was made.

| Acceptance area | Current evidence | Status |
| --- | --- | --- |
| Review indexing | Focused DB/RQ integration; 20 maximum; duplicate active job rejected; persisted count and citation verified | Implemented; browser check pending |
| Global audit timeline | Focused API integration confirms administrator authorization, filter, actor/resource identity and metadata redaction | Implemented; browser check pending |
| Failed evaluation demonstration | Separate fixed fixture/suite; one failed check persisted; frozen core descriptor unchanged | Implemented; browser check pending |
| Prior session/security/error behaviors | Earlier JWT, session, role, sign-out and `unsupported_edit` evidence in TEST_REPORT.md; not repeated | Existing evidence |
| Lint/format | Repository Ruff lint and formatting | Pass |
| Mypy | Supported locked environment unavailable; details in TEST_REPORT.md | Pending |
| Screenshot evidence | 14 prior images preserved; 3 new feature captures not yet made | Pending |
| Final Phase 9 acceptance | Browser and mypy gates remain | **HOLD** |


### Traceability to the original Phase 9 acceptance criteria

| Original criterion area | Evidence and current status |
| --- | --- |
| One Streamlit UI exposes all 11 demo journeys | Previous developer walkthrough evidence covers the original pages and flows. The new indexing, audit and failure-demo controls are implemented but not browser-checked. | Partial |
| Backend outcomes, typed SQL values and numeric authority | Previously manually verified and covered by existing API/UI tests; no metrics path changed here. | Pass on existing evidence |
| API RBAC and session isolation; no rerun duplicate writes | Prior JWT, role, session-state and idempotency evidence remains. New endpoints are admin-gated and indexing active jobs are unique. | Pass on existing evidence; new screens pending |
| Errors remain visible and sanitized | Existing `unsupported_edit` and generic exception handling evidence remains; new job failures expose stable safe codes. | Pass on existing evidence |
| Exact-text ticket approvals, rejection history, linked revisions and audit | Previously manually verified; append-only audit schema unchanged. Global listing is newly implemented and its API test passes. | Pass on existing evidence; new UI pending |
| Narrow screens usable | Developer previously verified the existing narrow layout; new admin tables/forms have not had a narrow viewport check. | Partial |
| Screenshots and UI/API tests | 14 historical screenshots are preserved; 3 relevant new captures and browser evidence are pending. Focused new API integration tests pass. | Partial |
| Developer can complete the acceptance journey from browser without hidden APIs | New workflows are accessible in UI, but no real-browser check has been completed for them. | Pending |

The original prompt's approval gate therefore remains open.

## Final Phase 9 decision (2026-12-04)

**ACCEPT.** The final developer browser confirmation, four additional screenshot captures and the locked Python 3.10 strict mypy result close the earlier HOLD. The delivered UI covers the 11-step demo, including successful indexing, a newly enriched review citation, the global audit timeline and the separate controlled failure. The frozen regression result remains 48 passed and zero failed. No Phase 9 blockers remain. The decision applies only to Phase 9.

The [final test report](TEST_REPORT.md#final-phase-9-acceptance-evidence-2026-12-04) records the gates, skips, changed files and inherited limitations. The [screenshot index](../../frontend/demo/screenshots/README.md) lists the 18 retained captures.

## Phase 10A local deployment review (2026-12-05)

Recommendation: **ACCEPT**, pending developer sign-off. The isolated five-service startup, clean-checkout interactive demo login, frozen fixture descriptors, repeat startup, recreation, persistent data and shutdown checks passed. Required assets remain separately provisioned. See the [deployment evidence](TEST_REPORT.md#phase-10a-local-deployment-verification-2026-12-05) and [startup guide](../development/LOCAL_STARTUP.md). Subsequent Phase 10 stages require separate authorization.

## P10B–D combined release review · 2026-12-06

The developer confirmed acceptance of phases 0–9 and P10A, and authorized P10B–D in one execution. Recommendations are **P10B ACCEPT, P10C HOLD and P10D ACCEPT**. Recovery matched all 22 public tables, both file hashes and valid vector indexes. The final service-backed backend suite passed 134 tests and the frontend passed 18. Local Ollama generated a cited answer and a support draft with persisted traces. The remaining high/critical container and model-runtime advisory findings withhold release clearance. P10E has not begun. [Consolidated criteria, evidence, inventory and developer checklist](RELEASE_REVIEW.md)

## Source ownership and publication preparation — 2026-12-07

The developer confirms all ReviewIQ source code, including `absa.py`,
`absa_component.py`, `nlp_runtime.py` and `summary_component.py`, was originally
developed by the developer or Codex under the implementation plan, with no
knowingly copied third-party source modules. Original project code is licensed
under MIT (LICENSE); THIRD_PARTY_NOTICES.md records external attribution.
This confirmation supersedes earlier source-ownership publication holds.
External weights, uncleared training data, caches and private artifacts remain
excluded. Conditional local-only synthetic-data security acceptance is unchanged;
no production-readiness claim is made. Independent operator reproduction and
hosted CI remain unverified, not newly performed. Publication preparation and
staging are authorized; committing and pushing still require developer approval.
