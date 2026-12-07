# ReviewIQ release review · 6 December 2026

## Published source release — 7 December 2026

Commit [33b28f8](https://github.com/vivek-pippalla/reviewiq/commit/33b28f80e1823890d977258cc88b0445e7b3b48d) was published to `main`. [GitHub Actions run 13](https://github.com/vivek-pippalla/reviewiq/actions/runs/47772819436) passed backend, frontend and Compose jobs on that commit. Original project code is [MIT licensed](../../LICENSE) with [third-party notices](../../THIRD_PARTY_NOTICES.md). External weights, historical training data and private materials remain excluded. P10C and P10E retain their conditional local-only synthetic demonstration scope. Independent reproduction and human model-quality assessment remain pending. References below to an uncommitted candidate, blocked publication or unavailable hosted CI describe the review before publication.

## Developer decision — 7 December 2026

This section records the decision before the source release was published. See the published release record above for current licensing and hosted CI status.

The developer **explicitly accepts the documented residual SQLite, libxml2, high-severity reachability-assessment and CPU Torch wheel-audit risks solely for a local-only, synthetic-data portfolio demonstration**. P10C is **conditionally ACCEPTED** on that scope. The advisory inventory, scanner findings and limitations remain open; this decision is not a production security clearance.

P10E review supports a **conditional local demonstration release** using the accepted P10A/B/D evidence and P10C verification. Full independent reproducibility remains **NOT VERIFIED**: another operator has not followed the README on a separately provisioned Windows machine. Hosted CI on this uncommitted candidate is also unverified. Model-quality assessment and project, legacy-asset and model redistribution rights remain open. These items prevent a claim of production readiness or publication clearance. The existing synthetic demo can be shown locally; do not represent it as an independently reproduced or production-ready release.

Final Git hygiene review: no paths are staged; `git diff --check` found no whitespace errors. The working tree contains the previously reported release changes and 18 untracked candidate files, including a 1.7 MB trimmed synthetic recording. Local credentials, backups, raw diagnostics, training data, caches and model weights remain ignored and were not staged. The earlier candidate secret review found no confirmed credential within its scanned scope; it did not cover ignored local files, binary weights or Git history. Four previously tracked NLP modules still require redistribution-rights review before any publication. No commit or push was performed.

## P10C remediation update — 7 December 2026

Historical pre-sign-off recommendation: HOLD. The developer decision above supersedes this status for the stated local demonstration scope. P10A, P10B and P10D evidence below was retained, not rerun.

Targeted changes: Python 3.11.15 → 3.11.18 (Bookworm); PostgreSQL 16.10/pgvector 0.8.0 → 16.16/0.8.7; Redis 7.4.2 → 7.4.12 (Alpine 3.22). Base image digests are pinned. Minimal derived database/broker images apply vendor OS updates that were absent from upstream images. Application Debian images also apply available Bookworm updates. No cross-distribution library substitution or model change was made. OS repositories remain time-dependent; final image IDs and installed versions identify this verified build.

Torch 2.9.1+cpu → 2.13.0+cpu and Transformers 4.57.3 → 5.10.1 resolved against existing backend constraints and the supported Python 3.10–3.12 range. Transformers 5.10.0 was rejected because it is yanked. The only application source changes remove two obsolete typing suppressions; loading, revisions, offline flags, grounding, fallback and inference contracts are unchanged. The existing `uv.lock` was regenerated; no GPU package was requested. Frontend pip 24.0 → 26.3 and setuptools 79.0.1 → 84.1.0 address packaging advisories. [Transformers package metadata](https://pypi.org/project/transformers/5.10.1/) · [official CPU Torch releases](https://pytorch.org/get-started/previous-versions/).

The machine-readable [inventory](RELEASE_ADVISORIES.json) preserves the original scans and adds a `remediation` section with before/after counts, exact package/CVE rows, available fixes, applicability, prerequisites and residual risk. Counts are raw package/advisory matches, not unique CVEs or proven exploitable paths. No ignore file or vulnerability suppression was introduced. Changes in the scanner database can also affect before/after differences.

Residual OS assessment:

- SQLite findings require crafted SQLite SQL, databases, FTS indexes or changesets. ReviewIQ uses PostgreSQL and has no SQLite upload/query path. Bookworm still lacks the reported fixes; this reduces application exposure but does not patch the installed library. [Debian CVE-2025-7458](https://security-tracker.debian.org/tracker/CVE-2025-7458).
- PostgreSQL's libxml2 remains affected, including CVE-2026-6653. The application does not issue XML SQL operations, but a direct database user can reach XML facilities. Debian defers this Bookworm fix; importing newer-suite libraries would expand compatibility risk. Keep the database private and do not accept arbitrary XML/SQL. Developer disposition remains required. [Debian assessment](https://security-tracker.debian.org/tracker/CVE-2026-6653).
- CVE-2023-45853 is a source-package match: Debian states vulnerable MiniZip code is not built into Bookworm's zlib binary. It remains visible in raw counts with a vendor-supported not-affected assessment. [Debian evidence](https://security-tracker.debian.org/tracker/CVE-2023-45853).
- Remaining Kerberos KDC/kadmind, systemd-homed, mount/ACL, terminal-database, Perl archive and LZH utility paths are not exposed by the configured application. Their prerequisites and caveats remain explicit per advisory. Authentication, bounded input, private services and non-root application processes reduce exposure; local deployment alone is not a risk waiver.

The final upstream-version audit reports no known Torch 2.13.0 or Transformers 5.10.1 advisories. Exact `+cpu` wheel scanning is unsupported by pip-audit/PyPI; upstream-version results are not an independent binary audit. Existing read-only, pinned model caches remain essential: model deserialization is not a safe interface for attacker-controlled artifacts.

Fresh execution results are recorded in TEST_REPORT.md: all five final services were healthy; offline CPU MiniLM, DeBERTa and BiLSTM inference passed; all 134 backend tests passed across the main run and focused reruns, and frontend 18/18 passed. Final lint, formatting and strict typing passed. Raw OS counts are 325 high / 9 critical versus 477 / 36 before remediation; audited application Python findings are zero, subject to the CPU-wheel limitation above. The isolated verification stack was stopped with its volumes retained. The final developer decision is whether the documented residual OS risk is acceptable for this release. No external deployment, commit, push, new feature, model download or training was performed.

The developer accepted phases 0–9 and P10A and authorized P10B–D together. This review covers a local workstation with synthetic data. The initial checkout was already dirty from P10A. No commit, push, external deployment or final acceptance was performed.

| Stage | Recommendation | Basis |
| --- | --- | --- |
| P10B persistence and recovery | **ACCEPT** | Two cold logical restores, complete database comparison, checksummed private file recovery, authenticated retrieval, refusal and corruption checks. |
| P10C security and release verification | **CONDITIONALLY ACCEPTED** | Developer accepted the documented residual security risks on 2026-12-07 for the local synthetic demonstration only; advisory records remain open. |
| P10D documentation and presentation | **ACCEPT** | Operator, developer, architecture, model/data and interview instructions now describe the implemented local stack. Human quality assessment and artifact rights are disclosed. |
| P10E | **CONDITIONAL LOCAL DEMO ACCEPTANCE** | Existing release evidence supports a local demonstration; independent operator reproduction, publication rights and hosted CI on this candidate remain unverified. |

## Acceptance matrix

| Phase 10 criterion | Result | Evidence or boundary |
| --- | --- | --- |
| Clean setup, synthetic accounts, local stack, migration, restart/recreation and durable secrets | PASS | Developer-accepted P10A clean-checkout run at separate ports. Fresh P10B–C starts, migrations and account login on disposable projects. Separate-provisioned weights and Docker cache were available. |
| Explicit recovery unit, writer control, file integrity and configuration recovery | PASS | PowerShell wrappers, PostgreSQL custom dump, revision, inventory, SHA-256 and completion marker. API/worker stopped, no other DB clients and no nonterminal jobs. Operator must exclude out-of-band writes. |
| Source isolation and safe rollback | PASS | Distinct project volumes and ports. Destination name must be confirmed. Existing volumes are refused. Snapshot restoration into matching binaries is the rollback path. |
| Real DB/file restore, index, retrieval and authentication | PASS | See the evidence immediately below. |
| Local ports, roles, validation, audit and sanitized errors | PASS | Runtime bindings, code and integration tests. Security scope is a trusted single host and Docker administrator. |
| Dependency and repository secret scans performed | PASS | Installed-container package inventory with pip-audit and candidate file scan with detect-secrets. Scope, findings and gaps below. |
| All high-severity dependency findings resolved or release withheld | CONDITIONAL | The developer explicitly accepted the documented residual risks for a local synthetic demonstration. Unqualified security clearance is **NOT VERIFIED**. |
| Real selected-provider answer, citations and persisted call trace | PASS | Local Qwen, exact prompt hashes, timing, tokens, citation and observed output below. |
| Customer Intelligence and Support Operations workflows | PASS | Real imported review and approved documents, RQ processing, model calls, scoped evidence, human-decision API and durable history. Browser coverage is specified separately. |
| Operational failures | PASS | New negative recovery tests. Full backend checks exercise invalid config, missing authorizations, invalid uploads, provider failure, abstention, job retry/recovery and redaction. |
| Documentation, engineering diagrams, model/data cards and source attribution | PASS | README, operator guide, architecture, database, API, cards and linked baseline. |
| Portfolio screenshots and reproducible walkthrough | PASS | All 18 original PNGs inspected as a contact sheet against the index. Selected images show synthetic material, cited text and decision history. No visible password or bearer token. |
| Independent operator reproduces final README in another environment | NOT VERIFIED | P10A clean materialization and this host's isolated Compose projects are the available evidence. |
| Independently assessed model quality / external artifact redistribution | NOT VERIFIED | Exact historical training rows and independent labels are unavailable. The original code is MIT licensed. External model and dataset terms are separate. |
| Hosted CI on published release | PASS | [Run 13](https://github.com/vivek-pippalla/reviewiq/actions/runs/47772819436) on `33b28f8`. The pre-publication local workflow validation is recorded below. |
| Optional hosted deployment | Outside authorized scope | Local Compose is the selected deployment. |
| Final developer sign-off | CONDITIONAL | Developer authorized P10E and accepted the documented residual security risk for a local synthetic demonstration; independent reproduction and publication clearance remain pending. |

## P10B recovery evidence

Source `reviewiq-p10b-src6` used API/UI ports 18660/18661. A separate destination `reviewiq-p10b-dst6` used 18662/18663. PostgreSQL and Redis had no published ports. The API imported the repository's one-row `review_index_test.csv`. RQ completed import and `warranty_policy.txt` extraction, and an administrator approved the document. Writers were stopped before running `backup.ps1`.

| Recovered fact | Observed result |
| --- | --- |
| Database and migration | PostgreSQL tools 16.10, pgvector 0.8.0, Alembic `0009_review_index_jobs` |
| Source and initial restored counts | 3 users, 1 product, 1 review, 1 document, 1 chunk, 2 jobs in each |
| Initial database.dump SHA-256 | `965943c7f2f3e66a39d69220a501aab48cf27a85f85d509014f7989d94fcaff6` |
| Original warranty SHA-256 | `2bfb337e5f8f25a940906dab5bb2bbac76ca172c783cd52ffb07bfa7048b25c1` |
| Original CSV SHA-256 | `87f03abb91c6c881de877a3e23f672defcbf7cda3ea53b70e5c566b00ef82765` |
| Authenticated representative use | Admin and support logins succeeded with restored user hashes and a newly signed token. A scoped query returned the actual approved warranty passage, rank 1 in both vector and lexical paths. |
| Resolved document citation | Document `ee15a618-7d99-42f6-9272-86e5c349b6b9`, version 1, chunk `43d65a65-7206-540c-b237-4491fa69b2a6` |
| Finalized scripts | A second fresh backup and restore to `reviewiq-p10b-final6` matched counts and complete row-content fingerprints for **22 public tables**. Both document and review vector indexes reported valid. Upload directory 0700, UID 10001. Backup Windows ACL protected with one principal. |
| Original environment | Source still had 3 users, 1 review, 1 document, 0 tickets and 2 jobs after the destination workflows. No command targeted a Phase 9 project or volume. |
| Failures | Wrong project confirmation, missing path, absent completion manifest, pre-existing destination volume and live writers refused. A corrupt revision caused checksum failure in a separate target before any user table existed. |

The finalized synthetic backup is retained locally under `tmp/p10b-final6/`. Disposable containers were stopped after verification. Their volumes retain the evidence. Backups include password **hashes** and application content. The database role password, JWT key, environment files, model cache and RQ broker state are outside the archive. Recovery requires a fully drained ledger and trusted backups. Private directories are needed on the storage medium and for off-machine copies. [Runbook](../development/LOCAL_STARTUP.md)

## P10C security and release journeys

- **Authentication and resource access.** New configs have separate cryptographically random 256-bit keys and an owner-only Windows DACL. Older files could inherit access for local Users. Setup tightens permissions without changing key bytes. A cross-owner test failed safely and requires the file owner. Argon2id, fixed HS256, issuer/audience/expiry checks, active users and per-route role/ownership checks remain in service. Logout clears session state. Tokens can remain valid until expiry. PostgreSQL data directory was 0700, uploads 0700, Redis data 0755 inside its private named volume.
- **Untrusted input.** Upload request bodies have a transport cap and a 10 MiB file cap. The original name is metadata and storage keys are generated UUIDs. Extraction applies format-specific bounds. SQL takes bound values and bounded catalog choices. Document and review scope are applied before retrieval. Evidence is validated against retrieved IDs. Support approval rechecks current applicability and revision. Prompt injection and semantic errors remain possible outside the tested threat model. There is no outbound customer action.
- **Audit and privacy.** State changes and decisions record actor, request and revision. The audit browsing endpoint allows administrator access with selected metadata. Client errors carry a code and request ID. DB administrators, local Docker operators and the machine remain trusted. Production-grade isolation, retention and external penetration testing were outside this review.
- **Configuration fix.** The inherited release Compose file enabled an optional fine-tuned FLAN fallback despite the supplied freeze. The release worker now explicitly sets `REVIEWIQ_SUMMARY_FLAN_ENABLED=false` and setup no longer requires its weights. Verified on the recreated container. The score baseline and source fixtures were preserved.
- **Security fixes.** Baseline scans found advisories on PyJWT 2.10.1 and Starlette 0.46.2, including token validation and multipart parsing. Upgraded the constrained FastAPI/Starlette pair to 0.136.3/1.3.1 and PyJWT to 2.15.0. The rebuilt API reported those exact versions. Neither package was flagged on rescan. The new lock retains the previous NLP pins.

### Dependency scan

pip-audit **2.10.1**, PyPI advisory service, exact installed Python distributions from the API, worker and frontend. Counts below deduplicate advisory IDs within a package. The advisory service returned duplicate records for some IDs.

| Package | Findings and scope | Disposition |
| --- | --- | --- |
| PyJWT / Starlette | Baseline contained 17 / 7 distinct IDs. Rebuilt runtime scan had zero for these packages. | Remediated and revalidated. |
| Transformers 4.57.3 | 6 distinct IDs: PYSEC-2025-217 and PYSEC-2026-2288, 2289, 2290, 3929, 4174. Reported code paths include checkpoint conversion, training/resume and model loading/saving. | Trusted pre-staged artifacts, offline mounts and zero training in the release path reduce exposure. Upgrade across major versions needs model compatibility evidence. Remains open. |
| Torch 2.9.1+cpu | The exact wheel is outside PyPI's advisory lookup. A separate lookup for upstream 2.9.1 returned PYSEC-2025-194, 195 and PYSEC-2026-139, 1856, 2286. | Upstream-version evidence only. Includes checkpoint and native operation findings. Operator-provided models are trusted. Exact CPU-build applicability still needs disposition. |
| Frontend pip 24.0 and setuptools 79.0.1 | 6 and 2 distinct IDs respectively in the installed packaging tools. | Dependency installation is a trusted image-build step. No end-user package installation route. Reassess when refreshing the base image. |

API inventories contained 51 distributions initially and 52 after the fix. Worker inventories contained 100. Frontend contained 43. Python-package scanning does not cover Debian/Alpine packages, Docker, Ollama binaries or bundled model data. This release review makes no clean-image or production assurance claim.

### Customer Intelligence

A synthetic import, explicit enrichment and review-index job all succeeded. The scope used product `12cea9c3-dd57-45af-afd0-0a034d92a397`, January 2026, pipeline `overall-bilstm-absa-1` and aspect `battery_life`. The answer to “Why do customers mention battery problems?” was **Negative feedback (persisted analysis): "battery drains within three hours"**. The linked original reads “The battery drains within three hours and requires frequent charging.”

The API returned `review:5c1385e7-39f6-4c39-a95b-bfb1b25e7fb7` and retrieval run `321ebd66-4e91-43bb-a83e-24f81b94a55b`. PostgreSQL model run `267c6f1e-ba5c-4663-a2c0-2a61ed3d8436` recorded local Ollama `qwen2.5:3b`, prompt `review-extractive-2`, SHA-256 `d0f77a3b2db282e2cfa51ba0970ecf0e2299e02209d287bbba8b33c3fe4137b7`, **14,568 ms**, 88 input and 11 output tokens, succeeded. Latency is one observation.

### Support Operations

The restored warranty passage and a second approved troubleshooting document backed the synthetic warranty ticket. An initial intake without an external ID or idempotency key correctly returned 422. A valid intake supplied both a synthetic order reference and an external ID. The support account classified ticket `851c94e6-eff4-438b-b65c-f381bbd1eb46`. The draft opened “Thank you for letting us know.” and included the stored instructions to use the supplied cable and compatible power adapter, followed by the policy passage requiring human review of product and order details.

The RAG run was `76151694-1117-4387-bed4-babb9e25cad1`. Model run `f6b6e246-d8a2-4456-869a-5fe3c45d1535` recorded Ollama `qwen2.5:3b`, `support-1`, SHA-256 `50d3cf224acefbe0a049c596c8826340025cb0fbc6f6670a5bf3ede0d98eeb70`, **62,665 ms**, 324 input and 244 output tokens, succeeded. A test-driven human-decision request rejected revision 1, action `e4a733af-7c7b-4a1d-abad-d51e846e8689`, with reason “Synthetic release review requests more order detail.” The decision, exact text, citations and audit history remained available. This exercise verifies workflow behavior. Independent human assessment of draft usefulness remains open.

## P10D portfolio deliverables

The [README](../../README.md) supplies a quick start, screenshots and limitations. The [operator guide](../development/LOCAL_STARTUP.md) covers Windows execution policy, CMD, secrets, assets, development, failure handling, backup and rollback. The [architecture](../architecture/ARCHITECTURE.md), [database](../architecture/DATABASE.md) and [API](../architecture/API.md) references describe implemented boundaries. The [model card](../ai/MODEL_CARD.md) and [data card](../ai/DATA_CARD.md) distinguish upstream terms, local artifacts, synthetic expectations and missing independent labels. The [demo guide](../../frontend/DEMO_GUIDE.md) provides a container-only synthetic order seed and a four-scene interview outline. The [screenshot index](../../frontend/demo/screenshots/README.md) retains the 18 original browser captures. Phase 8's accepted 48/48 result remains historical. The small Phase 6 retrieval benchmark remains descriptive.

## Final validation notes

- The first full service-backed run recorded 123 passes, one failure and 11 setup errors. New test databases lacked the release pgvector initialization. The knowledge test expected generic failure after deliberately raising a timeout. The shared fixture now initializes pgvector and the assertion requires the specific timeout status. No frozen evaluation input or expected quality score was edited.
- The next full run recorded 131 passes, two failures and two errors. A synthetic source row appeared as an unrelated pending document job, a live worker could consume the evaluation test's shared Redis queue, and a migration inherited the two-second web query budget under load. The fixture now represents a completed source job, each isolated database gets its own queue and Alembic DDL has a bounded five-minute statement timeout within its transaction. Schema definitions and request budgets were preserved.
- On the patched dependency lock the database-free profile recorded 88 passes and 46 skips. Its skip reasons require PostgreSQL/Redis or the named Phase 3 worker fixture. Two upstream TestClient deprecations concerning HTTPX and AnyIO were visible. The service-backed gate exercises these categories with disposable infrastructure.
- Strict mypy 1.16.1 on locked CPython 3.10.19 passed for all 38 application/Compose-verifier files. Ruff 0.12.1 lint passed for backend and frontend, and 93 Python files passed the formatting check. Frontend pytest passed all 18 tests with one Windows pytest-cache permission warning. Actionlint 1.7.7 validated the workflow with exit 0. CI now also defines frontend lint, formatting and tests. Hosted CI on this unpushed tree remains unverified.
- The recreated API and worker were healthy with the patched dependencies. Headless Chrome used the release UI, submitted the product-scoped battery question, opened the exact source excerpt, and displayed the rejected revision, its exact draft, decision and audit timeline. A first automation attempt timed out with the product picker open. Closing it allowed the replay to pass. The [24.08-second recording](../../frontend/demo/release-walkthrough.webm) begins after sign-in. It augments all 18 original screenshots. No credentials were shown.
- The original BiLSTM/tokenizer SHA-256 values matched the configured pair. The notebook's code cells reference the 700k CSV, split seed 0, validation fraction 0.1 and length 320. No notebook outputs or weights were republished. No model training or weight downloads occurred.

### Final deterministic and security gates

| Gate | Result |
| --- | --- |
| Backend full release suite, locked Python 3.10.19, fresh migrated PostgreSQL/Redis and Linux worker | **PASS — 134 passed, 0 skipped, 2 upstream deprecation warnings, 180.57 s**. Command from `backend/`: `uv run --locked --offline python -m pytest -q -rs -p no:cacheprovider --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp_p10last6`. Used a new `reviewiq-p3check-` project, test ports 55432/56379 and per-database queues. |
| Frontend pytest | **PASS — 18 passed**, one cache-permission warning. |
| Migration and CI fault smoke | **PASS**. Both dependency outages kept liveness at 200 and changed readiness to 503, followed by 200 after recovery. Worker smoke passed before and after. Alembic uses a five-minute DDL statement timeout. One concurrent probe during the planned PostgreSQL outage observed connection refusal. |
| Release documentation links and screenshots | **PASS**. Local link checker resolved all 57 checked portfolio paths and matched the 18 indexed PNGs exactly. Protected fixture files and existing screenshots had no diff. |
| Browser real-provider trace after image replacement | **PASS**. Model run `158aa374-c4df-4d2a-90d7-4e16d2243148` recorded `review-extractive-2`, 25,213 ms, 88/11 tokens, succeeded. The timeline shows the original human-decision request from the API exercise. |
| Repository secret scan | **PASS within scanned scope**. detect-secrets 1.5.0, explicit candidate paths with credential verification disabled. The final pass enumerated 191 tracked and untracked candidate paths. It flagged 25 high-entropy hexadecimal values, five keyword findings and one Base64 heuristic match. Review identified artifact/fixture digests, synthetic test placeholders and a setup snapshot path. No confirmed credential. Screenshot review covered synthetic images separately. Local secret files, binary weights, ignored private data and Git history were outside the scan. |
| OS and Python release clearance | **HOLD**. See the machine-readable [advisory inventory](RELEASE_ADVISORIES.json) for package, installed version, severity and available fixed versions. The original build and prior GitHub Actions success do not clear this candidate. |

Trivy 0.69.3 scanned installed Debian dpkg and Alpine apk metadata copied from the five release containers. Only high and critical OS matches were requested. Debian required its native release marker. The initial unidentified-OS results were discarded and all four Debian inventories were rescanned using the same advisory database. Findings count package/advisory pairs. Identical packages in different images appear in each image's count.

| Container | Distribution | High | Critical |
| --- | --- | ---: | ---: |
| API | Debian 12.15 | 96 | 5 |
| Worker | Debian 12.15 | 96 | 5 |
| Frontend | Debian 12.15 | 96 | 5 |
| PostgreSQL/pgvector | Debian 12.11 | 164 | 19 |
| Redis | Alpine 3.21.3 | 25 | 2 |

For example, Trivy identified CVE-2026-31789 in the Redis image's libssl3/libcrypto3 3.3.3-r0 and reported 3.3.7-r0 as the fix. In the application images it reported three critical Perl findings with Debian fix 5.36.0-7+deb12u4, alongside SQLite and zlib matches without a reported fix. Package presence establishes a review item. Reachability and the exact scope of any backport require individual verification. The scan covers packaged OS libraries. It does not establish absence of advisories in manually installed binaries, the host, Ollama or the model files. PostgreSQL and Redis remained private throughout. These residuals are the reason for withholding release clearance.

### Repository disposition and developer review

Keep the current AGENTS.md, root lifecycle scripts, explicit Windows configuration, Docker build rules, backup/restore, API/static-check fixes, release documentation and trimmed recording. Preserve the following local tools on disk and exclude them from the candidate.

| File | Decision |
| --- | --- |
| `backend/scripts/phase6_generation_diagnostic.py` and `backend/tests/test_phase6_diagnostic.py` | Private raw diagnostic and its paired test. They are excluded from Git and runtime images. |
| `compose.local.yaml` | Developer-only database port override. The release always selects the root `compose.yaml` explicitly. |
| `scripts/generate_gemini.py` | Hosted-provider dataset generator. Excluded and never run. |
| `AGENTS.md` | Keep as a contributor reference with current phase boundaries. It contains no deployment secrets. |
| Previously tracked NLP modules matching ignore rules | `absa.py`, `absa_component.py`, `nlp_runtime.py`, `summary_component.py`. Ignore rules do not remove indexed files. Preserve history and resolve publication rights separately. |

**Consolidated developer checklist**

1. **COMPLETE for the local synthetic demonstration:** patched images and CPU runtime were verified; the developer explicitly accepted documented residual security risks on 2026-12-07. Advisory records remain open.
2. **PENDING independent reproducibility:** another operator must use the README on a separately provisioned Windows environment, obtain permitted assets/caches and inspect both cited journeys before that claim is made.
3. **COMPLETE for original source publication:** MIT licensing and hosted CI are recorded above. Legacy data and model artifact redistribution clearance and independent human model-quality assessment remain pending.

The final expanded mypy gate included the migration files. It found two missing return annotations in the historical support migration. After annotating its two entry points, strict mypy passed **48 source files**. Migration SQL did not change. The final disposable database reported both current and head as `0009_review_index_jobs`. The authenticated browser and integration checks were performed before the annotation-only edit. No further model call was needed.

## Exact working-tree inventory

The table below is the candidate diff against the current local HEAD, including the inherited P10A changes. M means tracked modification and ?? means present but untracked. The original P10A working tree already included changes to .env.phase1.example, .gitignore, README.md, compose.yaml, PHASE_STATUS.md and TEST_REPORT.md, and untracked .gitattributes, AGENTS.md, the two frontend Docker build files, LOCAL_STARTUP.md, the three lifecycle scripts, their Compose helper and four private diagnostic/developer files. The four private files now match explicit ignore rules. No files were staged or deleted.

~~~text
M  .env.phase1.example
M  .github/workflows/phase1.yml
M  .gitignore
M  README.md
M  backend/migrations/env.py
M  backend/migrations/versions/0006_support.py
M  backend/pyproject.toml
M  backend/tests/test_phase2.py
M  backend/tests/test_phase4c.py
M  backend/tests/test_phase5_integration.py
M  backend/uv.lock
M  compose.yaml
M  docs/ai/MODEL_CARD.md
M  docs/architecture/API.md
M  docs/architecture/ARCHITECTURE.md
M  docs/architecture/ARCHITECTURE_DECISIONS.md
M  docs/architecture/DATABASE.md
M  docs/development/IMPLEMENTATION_PLAN.md
M  docs/publication_scope.md
M  docs/reports/PHASE_STATUS.md
M  docs/reports/TEST_REPORT.md
M  frontend/DEMO_GUIDE.md
?? .gitattributes
?? AGENTS.md
?? backup.ps1
?? docs/ai/DATA_CARD.md
?? docs/development/LOCAL_STARTUP.md
?? docs/reports/RELEASE_ADVISORIES.json
?? docs/reports/RELEASE_REVIEW.md
?? frontend/.dockerignore
?? frontend/Dockerfile
?? frontend/demo/release-walkthrough.webm
?? restore.ps1
?? scripts/compose-runtime.ps1
?? scripts/recovery.sh
?? setup.ps1
?? start.ps1
?? stop.ps1
~~~

<details><summary>Ignored working-tree paths at verification (directories collapsed)</summary>

~~~text
.agents/
.claude/
.env.example
.env.phase1
.env.reviewiq-local
.env.reviewiq-p10-acl6
.env.reviewiq-p10-acllegacy6
.env.reviewiq-p10a-check
.env.reviewiq-p10b-dst6
.env.reviewiq-p10b-final6
.env.reviewiq-p10b-invalid6
.env.reviewiq-p10b-src6
.model-cache/
.mypy_cache/
.pytest_cache/
.pytest_tmp/
.pytest_tmp_dec6patched/
.pytest_tmp_p10a_clean_checkout/
.pytest_tmp_p10final6/
.pytest_tmp_p10last6/
.pytest_tmp_p9_acceptance/
.pytest_tmp_p9_closeout_20261204/
.pytest_tmp_p9_final4/
.pytest_tmp_p9_gaps/
.pytest_tmp_p9_gaps_final/
.pytest_tmp_p9_gaps_final2/
.pytest_tmp_p9_gaps_final3/
.pytest_tmp_p9_index/
.pytest_tmp_p9_index2/
.pytest_tmp_p9_index3/
.pytest_tmp_p9_intel/
.pytest_tmp_phase8_finaldb_20261202/
.pytest_tmp_phase8_fix_20261202/
.pytest_tmp_phase8_full_20261202/
.pytest_tmp_phase8_integration_20261202/
.pytest_tmp_phase8_retry_debug_20261202/
.pytest_tmp_phase8_rqrun2_20261202/
.pytest_tmp_phase8_rqrun_20261202/
.pytest_tmp_phase8_trace_20261202/
.pytest_tmp_phase9_uv/
.pytest_tmp_release_dec6/
.ruff_cache/
.uv-cache/
.uv-python/
Amazon_Reviews.ipynb
__pycache__/
absa_with_llm.py
backend/.mypy_cache/
backend/.pytest_cache/
backend/.pytest_tmp_phase6_writable/
backend/.ruff_cache/
backend/.venv-3.10/
backend/.venv-3.12/
backend/.venv-p6-embed/
backend/.venv-p9-accept-py310/
backend/.venv-phase6/
backend/.venv-phase9-fixes/
backend/.venv-release10/
backend/.venv/
backend/app/__pycache__/
backend/migrations/__pycache__/
backend/migrations/versions/__pycache__/
backend/scripts/__pycache__/
backend/scripts/phase6_generation_diagnostic.py
backend/tests/__pycache__/
backend/tests/test_phase6_diagnostic.py
best_model.keras
compose.local.yaml
data/
docs/ai/legacy_nlp_audit.md
docs/development/CODE_STYLE.md
docs/operations/
docs/phase2-test.compose.yaml
docs/product/
docs/reports/P5_LIVE_EVIDENCE.json
docs/reports/PHASE6_DIAGNOSTIC_HTTP.json
docs/reports/PHASE6_DIAGNOSTIC_RETRIEVAL.json
docs/reports/PHASE6_LIVE_RESPONSE.json
docs/reports/PHASE6_RAW_OLLAMA_ASPECT_DIAGNOSTIC.json
docs/reports/PHASE6_RAW_OLLAMA_DIAGNOSTIC.json
docs/reports/PHASE6_RAW_OLLAMA_FINAL_PROMPT.json
docs/reports/PHASE6_RAW_OLLAMA_QWEN25_DIAGNOSTIC.json
evaluation/
frontend/.venv/
frontend/__pycache__/
frontend/api_client/__pycache__/
frontend/components/__pycache__/
frontend/pages/__pycache__/
frontend/tests/__pycache__/
llm_check.py
local_archive/
nlp.ruff.toml
results.json
scripts/__pycache__/
scripts/compare_absa_consolidation.py
scripts/evaluate_absa.py
scripts/generate_gemini.py
scripts/provision_phase4a.py
scripts/validate_absa.cmd
scripts/validate_phase3.cmd
scripts/validate_phase4a.cmd
scripts/verify_nlp_runtime.py
scripts/verify_phase4a_acceptance.py
summary.py
summary_with_llm.py
tests/
tests/__pycache__/
tests/test_absa_attribution.py
tests/test_absa_core.py
tests/test_absa_regressions.py
tests/test_nlp_providers.py
tests/test_summary_component.py
tmp/
tokenizer.pkl
~~~

</details>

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
