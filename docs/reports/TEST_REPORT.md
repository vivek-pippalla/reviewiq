# Phase 1 verification

## P10C final remediation verification — 2026-12-07

Fresh evidence from isolated `reviewiq-p3check-sec7`; accepted P10A/B/D, browser, recovery and Qwen provider evidence below was reused. Existing application/model behavior was preserved. Historical recommendation: **HOLD for developer residual-risk review**, not for Docker access. Subsequent [developer acceptance](PHASE_STATUS.md) supersedes that recommendation only for local synthetic demonstration; test evidence is unchanged.

| Final image | Baseline high / critical | Final high / critical |
| --- | ---: | ---: |
| API | 96 / 5 | 78 / 2 |
| Worker | 96 / 5 | 78 / 2 |
| Frontend | 96 / 5 | 78 / 2 |
| PostgreSQL | 164 / 19 | 91 / 3 |
| Redis | 25 / 2 | 0 / 0 |
| Total package/advisory matches | 477 / 36 | 325 / 9 |

Trivy 0.69.3 scanned the actual final images using its freshly downloaded database, OS packages, HIGH/CRITICAL, no suppressions. Raw JSON and logs are retained in `tmp/p10c-os-*-final.json`. Final image IDs and per-advisory dispositions are in [RELEASE_ADVISORIES.json](RELEASE_ADVISORIES.json). Remaining critical matches are SQLite (four images), source-only MiniZip/zlib (four; Debian binary not affected), and libxml2 (PostgreSQL). The release review explains applicability and the unpatched vendor limitations.

Final pip-audit 2.10.1 installed-package scans: API **6 → 0**, worker **6 → 0**, frontend **8 → 0** distinct package/advisory pairs. The separate upstream Torch check is **5 → 0** advisory IDs (some share a CVE). Exact CPU wheels are skipped by PyPI auditing; upstream `torch==2.13.0` was checked separately. No known findings is not proof of absence. All three application images passed dependency consistency checks (API 58 distributions; worker 102; frontend `pip check`).

Actual verification:

- Backend suite: initial non-Phase3 run **131 passed, 1 setup error**, 444.86 s; the document-approval fixture returned 409 once. The unchanged failed case passed its focused rerun (**1 passed**, 15.70 s). Phase3 CSV test passed; its live test initially stopped on an omitted harness JWT variable, then passed with the required variable (**1 passed**, 92.92 s). Thus all **134 distinct backend tests passed**, with no skipped tests or weakened assertions; this was not a single clean first run. Two upstream Starlette/httpx deprecation warnings remain. Logs: `tmp/p10c-backend-tests.log`, `p10c-focused-retest.log`, `p10c-phase3-tests.log`, `p10c-phase3-final.log`.
- Frontend regression suite: **18 passed**, 29.57 s. No browser walkthrough repeated; UI source and Streamlit version unchanged.
- Final Ruff lint and formatting passed (**72 backend files**); strict mypy passed (**38 source files**, `app verify_compose.py`). Two obsolete tokenizer type-ignore comments were removed to satisfy strict checking under Transformers 5.10.1.
- All five final Compose services were **healthy**. Worker smoke passed. PostgreSQL **16.16**, pgvector **0.8.7**, migration **0009_review_index_jobs** verified directly. API/UI remained loopback-bound; database/broker loopback test ports were supplied only by the existing test override.
- Final API and worker: real MiniLM CPU inference produced two finite normalized **384-dimensional** vectors; chunking preserved the exact source text. Socket connections were forbidden during the checks, and model cache mounts were read-only.
- Final worker: real DeBERTa ABSA succeeded on the synthetic sound/battery review, with positive sound and negative battery evidence spans. BiLSTM succeeded with negative score **0.2342529296875**, length **320**, and the original model/tokenizer hashes. Installed runtime was **Torch 2.13.0+cpu / Transformers 5.10.1**; CUDA build support was absent. Evidence: `tmp/p10c-api-inference-final.log`, `tmp/p10c-worker-inference-final.log`. No weights were downloaded or changed.

Operational notes: elevated execution provided Docker access; no host troubleshooting was needed. Image export was slow. The initial worker scan timed out waiting for exported layers and was replaced by a completed final-image scan. Temporary harness import/configuration errors were corrected without changing application contracts. Raw PowerShell logs sometimes wrap normal stderr as `NativeCommandError`; conclusions above use completed tool output and explicit assertions/health/version evidence, not that wrapper alone.

Candidate files changed in this remediation (pre-existing unrelated work preserved): `backend/Dockerfile`, `backend/Dockerfile.postgres`, `backend/Dockerfile.redis`, `backend/requirements-nlp.txt`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/app/embeddings.py`, `backend/app/document_chunks.py`, `frontend/Dockerfile`, `compose.yaml`, `docs/reports/RELEASE_ADVISORIES.json`, `docs/reports/RELEASE_REVIEW.md`, `docs/reports/TEST_REPORT.md`, `docs/reports/PHASE_STATUS.md`. Ignored `tmp/p10c*` holds temporary verification scripts, private test configuration and raw evidence; these are not release additions.


Executed 2026-11-28 on Windows with Docker Desktop Linux engine 29.5.2 and Compose 5.1.3. Finalized NLP source and the preserved Conda 3.10 environment were left in place.

| Local backend interpreter | Locked install | Pytest |
|---|---|---|
| CPython 3.10.19 | Passed in `backend/.venv-3.10` | 7 passed, 1 warning, 2.93 s |
| CPython 3.11.15 | Passed in `backend/.venv` | 7 passed, 1 warning, 2.74 s |
| CPython 3.12.12 | Passed in `backend/.venv-3.12` | 7 passed, 1 warning, 2.43 s |

The commands below reproduce the checks from `backend/` using the current repository-local pytest temporary path. The pytest command was repeated with `.venv-3.10` and `.venv-3.12` substituted for `.venv`.

```cmd
uv lock --check --python .venv\Scripts\python.exe
.venv\Scripts\ruff.exe check .
.venv\Scripts\ruff.exe format --check .
.venv\Scripts\python.exe -m mypy app verify_compose.py
.venv\Scripts\python.exe -m pytest -q -rs --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp
```

Lock check resolved 36 packages. Ruff passed and reported 6 formatted files. Mypy reported no issues in 5 source files. Pytest covers startup, invalid settings, redaction, request/correlation IDs, structured request logs, error envelopes and health behavior. Each run emitted one Starlette/AnyIO alias deprecation warning.

The live validation used a disposable Compose project and a generated process-only database password. From repository root, it executed `docker compose -f compose.yaml config --quiet`, `docker compose -f compose.yaml build`, `docker compose -f compose.yaml up --no-build --pull never --wait --wait-timeout 120`, and `backend\.venv\Scripts\python.exe backend\verify_compose.py --env-file .env.phase1.example`. The shell environment supplied the credential. Reproduce without that shell override using the private environment file and [local instructions](../operations/DEPLOYMENT.md).

- The Linux image built with CPython 3.11.15. All four services became healthy in 21.2 s with images already built. Readiness verified the installed pgvector extension.
- Loopback readiness returned 200. With PostgreSQL stopped and then with Redis stopped, liveness remained 200 and readiness returned 503 identifying the unavailable dependency. Each dependency restart restored readiness to 200.
- A separate RQ worker returned `pong` before and after the dependency fault checks.
- The first internal-network run confirmed Docker Desktop suppresses host port publishing. The final default network passed loopback verification. With `REVIEWIQ_NETWORK_INTERNAL=true`, a separate `up --no-build --pull never --wait --wait-timeout 120` recreated the network and brought all four services healthy. Network inspection returned `internal=true`. The worker smoke passed and the cache mount was writable with offline mode enabled.
- One container stats snapshot after the smoke checks showed about 47 MiB API, 19 MiB PostgreSQL, 4 MiB Redis and 67 MiB worker memory. CPU readings were 0.15%, 0.02%, 0.51% and 97.53% respectively during that sample. These are foundation measurements including a worker activity sample, with no model workload.

All 13 retained ABSA hashes matched during Phase 1 validation.

## Developer verification

On 2026-11-28 the developer independently verified the local foundation and approved Phase 1 completion:

- Python 3.10.19 dependency synchronization passed. Ruff lint passed and verified formatting for all 6 files. Mypy passed for all 5 checked source files.
- Pytest reported 7 passed and 1 non-blocking deprecation warning in 1.99 seconds.
- Compose configuration validation passed. The API and worker images built, all four services became healthy, and the RQ smoke test passed.
- With PostgreSQL stopped, readiness returned HTTP 503 while liveness stayed at HTTP 200. PostgreSQL recovery restored readiness to HTTP 200.
- With Redis stopped, readiness returned HTTP 503 while liveness stayed at HTTP 200. Redis recovery restored readiness to HTTP 200. The worker then restarted and passed another smoke test.

## Phase 1 acceptance

- [x] Pinned backend dependencies and validated Windows runtime matrix.
- [x] Startup, typed settings, sanitized logs and request correlation.
- [x] Linux Compose build, clean start and offline restart.
- [x] PostgreSQL/pgvector and Redis health, independent dependency failures and recovery.
- [x] Separate RQ worker processes a dummy job.
- [x] Local lint, formatting, type checking, tests and developer instructions.
- [x] Independent developer verification and completion approval.

## Outstanding checks

GitHub publication: **SUCCESS**. Hosted GitHub Actions: **PASS — developer confirmed** for the 17-file Phase 1 publication at `3d99760` on `main`.

**NOT RUN:** real-model runtime compatibility, reproducible offline model-cache seeding and tokenizer compatibility with actual artifacts, and Streamlit runtime verification. Offline foundation startup verified service health and cache mount writability. See [local setup](../operations/DEPLOYMENT.md).

## Phase 2 Codex verification

On 2026-11-28, the locked backend environment resolved 47 packages on Python 3.11.15. From `backend/`, `uv lock --check --python .venv\Scripts\python.exe`, Ruff lint and format, and `.venv\Scripts\python.exe -m mypy app migrations verify_compose.py` passed. Ruff verified 17 formatted files and mypy checked 15 source files.

With a disposable Compose project, synthetic process-only credentials, and `docs/phase2-test.compose.yaml`, Compose config and image build passed. All four services became healthy. `alembic upgrade head` in the API container succeeded and `alembic current` returned `0001_core (head)`. The backend command was:

```cmd
.venv\Scripts\python.exe -m pytest -q -rs -p no:cacheprovider --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp
```

Result: **10 passed, 1 warning in 8.95 s**. The warning was the existing Starlette/AnyIO alias deprecation. The suite included seven Phase 1 regression cases and tested required JWT claims, expired and tampered tokens, real PostgreSQL migration round trips and lineage constraints, repeated demo seeding, login and Redis throttling, database-backed roles and disabled users, product conflicts, append-only audit rows and rollback when auditing fails. The test explicitly verified the nullable job column has no FK and no ingestion table exists.

Stopping PostgreSQL and Redis separately produced readiness HTTP 503 with the correct dependency named. After each restart all services became healthy. The worker passed its smoke check after restart. The disposable project was removed.

## Phase 2 independent developer verification

On 2026-11-28, the developer independently verified Phase 2 on Windows with Python 3.10.19 and approved completion. Dependency synchronization and Ruff lint passed. Ruff formatting passed for 17 files and mypy passed for 15 source files.

All four Compose services became healthy. Alembic reported `0001_core (head)`. Pytest reported **10 passed, 1 existing deprecation warning in 5.10 s**. The RQ worker smoke test passed. The disposable containers, volumes and network were removed successfully.

Phase 2 publication: **SUCCESS** at `c9ea1d56dc261ff48a0a69d0c139541133d2760e` on `main`. Hosted CI: **PASS — developer confirmed**. The standalone Phase 2 live integration suite on Python 3.12 and interactive demo provisioning remain **NOT RUN**. The automated seed and HTTP contracts passed locally. Earlier model, offline cache/tokenizer and Streamlit verification limits still apply.

## Phase 3 verification

**Codex local verification (2026-11-28):** Ran `cmd.exe /d /c scripts\validate_phase3.cmd` on Windows against Docker Desktop's Linux engine. **PASS**, exit 0. Locked sync resolved 48 packages. Ruff lint passed and formatting checked 25 files. Mypy checked 22 source files. All four Compose services became healthy. Alembic reported `0002_ingestion (head)`. The consolidated pytest run returned **12 passed, 1 existing deprecation warning in 73.63 seconds**, with no skips. Worker smoke and disposable cleanup passed.

Live PostgreSQL, Redis and RQ assertions covered malformed and oversized uploads, row validation, auth/RBAC, concurrent upload replay, synchronous conflicts, asynchronous duplicate/conflict rows, preserved review text and upload hashes, retries after catalog correction, ticket CSV and API idempotency, and evaluation-row exclusion. Migration downgrade and re-upgrade confirmed the P2/P3 FK ordering. With Redis stopped, an upload committed in PostgreSQL despite the failed enqueue and completed through periodic reconciliation after restart. The interruption case established and expired a real database claim, verified stale-generation fencing, then let a real RQ worker finish. A PostgreSQL trigger injected a row-ledger write error after a source insert. The source write rolled back and the job succeeded on retry.

**Independent developer verification (2026-11-28):** Developer ran `scripts\validate_phase3.cmd` on Windows and approved Phase 3 completion. Locked dependency synchronization and Ruff lint passed; formatting passed for 25 files and mypy for 22 source files. All four Docker Compose services became healthy. Alembic reported `0002_ingestion (head)`. Pytest reported **12 passed, 1 existing deprecation warning, no skips, in 72.37 seconds**. RQ worker smoke passed. Disposable containers, four volumes and the network were removed. The consolidated script reported **PASS**. These results are developer-reported, distinct from the Codex run above.

**NOT RUN / outstanding:** hard process termination mid-transaction, and additional Python runtime variants for Phase 3. The real-database lease expiration test simulates interruption but is not a hard-kill test. Upload retention and cleanup of orphan files after an ambiguous commit remain operator work. Earlier outstanding checks remain unchanged.

Phase 3 publication and hosted CI: PASS, developer confirmed on 2026-11-28 at Git commit `9a5ec4a809ddd9d0a3819773a6179ba8b0529170`. This does not extend hosted coverage to the independent Windows live integration suite.

## Phase 4A observed verification (interim)

Standalone summary implementation added on 2026-11-28. Ruff check passed and four files were formatted. All 13 protected ABSA checksums passed. Initial pytest: 8 passed, 2 skipped, 1 setup error due to sandbox denial accessing .pytest_tmp. Retrying with authorized filesystem access: **9 passed, 2 skipped in 0.10 seconds**. No Phase 3 suite was repeated. These are mocked summary tests, not real-model quality results. Real FLAN/offline and Qwen smoke tests were SKIPPED (opt-in disabled). Full CMD validator, actual model loading, quality comparison, resource measurements, revision/digest verification and end-to-end offline ABSA loading remain NOT RUN. Legacy ABSA primary provider discrepancy is documented in TESTING.md. Interim implementation status at that run was incomplete; the completion verification below supersedes it.


## Phase 4A completion verification (2026-11-28)

**Codex verification, not independent developer acceptance.** `scripts\validate_phase4a.cmd` passed with exit 0: locked sync resolved 48 packages, Ruff lint passed, formatting checked nine files, all 13 retained ABSA checksums matched, and consolidated tests reported **60 passed, 3 skipped in 0.48 s**. The three skipped pytest checks were opt-in FLAN, Qwen and the retained ABSA smoke. The earlier validator run failed import sorting; imports and explicit Ruff configuration were corrected before this final passing run. A working-directory-dependent first-party classification failure was also fixed with the small nlp.ruff.toml configuration; final validation passed after that fix. No Phase 3 checks were repeated.

Real execution used the existing Python 3.10.19 Conda environment: torch 2.9.1, Transformers 4.57.3, spaCy 3.8.11, sentencepiece 0.2.1 and huggingface-hub 0.36.0. This is observed environment evidence, not a newly resolved complete NLP dependency lock.

| Check | Actual result |
|---|---|
| Canonical ABSA direct model-ID load, offline | FAIL: reproduced `OfflineModeIsEnabled` in tokenizer metadata lookup |
| Local-directory resource initialization + canonical inference | PASS: cached DeBERTa revision `10c9dff335a44073e1352360c3a7bc54dc58eb01`, one smoke review, zero attempted socket connections, 20.735 s including imports/load/inference |
| Qwen summary execution/schema/length | PASS on three generated fixtures; final calls 9.749, 8.196 and 9.230 s, each with keep_alive=0 (not warm-resident measurements) |
| Summary factuality review | LIMITATION: fixtures 1/2 preserve the central contrast, but fixture 3 adds a phone channel to the source's unspecified calls, even after a general factuality prompt correction. This is provisional Codex inspection, not independent quality acceptance |
| Qwen structured ABSA native span validation | FAIL: `invalid_evidence_offsets`; raw output assigned `clear` to offsets 0:6 instead of its actual source location. Invalid output is rejected; no invented offsets or benchmark-specific repair rules were added |
| FLAN actual loading/generation and real primary/fallback quality comparison | SKIPPED: local FLAN snapshot/revision not provisioned; no download attempted |

Retained evidence: `evaluation/phase4a_runtime.json` (initial offline and Qwen runs), `evaluation/phase4a_qwen_final.json` (final summary prompt and first structured ABSA failure), and `evaluation/phase4a_qwen_absa_diagnostic.json` (failure code and raw primary response). The latter reports shared default config max_new_tokens=120 at top level; the actual ABSA provider uses 512 via its explicit configuration override. The runner now records provider-specific configuration for future reports. No historical ABSA results or labels were edited.

Ollama reports version 0.40.18; installed `qwen3.5:2b` digest is `0689d44085e06d165161a8a9a1731344278cfb5aade63a3c3dbdb48ab54b130a`, artifact size 2,683,396,812 bytes, 1.9B Q8_0. These runtime identities are observed; redistribution clearance remains separate. The in-memory fallback/total-failure cases pass mocked tests, but the real Qwen-primary-to-fallback path was not separately executed. Bare canonical model-ID loading still needs the documented resource initializer.

**NOT RUN / pending acceptance:** real FLAN with a pinned revision, independent factuality/coverage review, a successful validated Qwen ABSA native output, real primary-failure fallback orchestration, complete locked NLP environment replay, peak total RAM, warm-resident Qwen latency, throughput and application-stack resource testing. No cost or independent ABSA performance figures are claimed. Phase 4A code is implemented and pending developer review; it is not developer-approved or validated for factuality. Phases 4B/4C remain untouched.


## Phase 4A focused remediation (2026-11-28)

Phase 4A remains **IMPLEMENTED / PENDING DEVELOPER REVIEW**. These are Codex observations, not independent developer approval. Final focused command `scripts\validate_phase4a.cmd`: **PASS**, exit 0; locked dependency sync, Ruff lint, 11 formatted files, **33 passed / 2 opt-in tests skipped in 0.32 s**, and all 13 protected checksums matched. Only changed component/provider tests ran. The prior canonical regression evidence was reused. An initial new boundary test exposed decimal-fragment acceptance; requiring whitespace at a sentence start fixed it before the final passing run.

Qwen evidence is aligned only when its exact quote occurs once in the original Unicode source. Repeated or missing quotes are rejected, not guessed. The live primary now passed offset validation (for example `clear` -> 13:18, `lasts only two hours` -> 35:55). Alignment copies the native data before adaptation. Canonical ABSA, its sentiment logic and all 13 protected artifacts remain unchanged. Raw Qwen mentions still sometimes contain opinion fragments rather than aspect names; source-valid offsets alone do not establish semantic mention correctness.

Qwen summary prompt `review-summary-3` requests exact complete source sentences. Structural grounding rejects introduced terms, partial words/decimal fragments, reordered sentences and excessive length. This is a conservative extractive constraint pending acceptance, not verified abstractive summarization. It can reject valid paraphrases and cannot guarantee that all cross-sentence context is selected.

FLAN revision `0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab` was explicitly provisioned after reviewing the publisher's Apache-2.0 declaration at https://huggingface.co/google/flan-t5-small. Eight files (safetensors only, no duplicate PyTorch/TF/Flax weights) were downloaded into ignored `.model-cache/`; all have recorded SHA-256 hashes. The sandbox initially blocked network access; the authorized escalated provisioning succeeded. No existing environment files, protected artifacts or project license were changed.

| Actual real-model check | Result |
|---|---|
| Pinned local FLAN loading/generation | PASS; model, tokenizer and manifest available, no non-loopback connections during inference |
| Qwen ABSA unique quote alignment | PASS on the existing smoke fixture; no native sentiment reclassification |
| Qwen -> FLAN with real HTTP connection failure | PASS on sound/battery fixture; actual FLAN revision and fallback reason recorded |
| Qwen -> canonical ABSA with real HTTP connection failure | PASS; actual DeBERTa revision, original evidence and canonical pipeline identity retained |
| Both providers unavailable | PASS: explicit failed result with null text and two failed attempts; no success-shaped placeholder |
| Unsafe FLAN candidate rejected | PASS on jacket fixture; actual loaded revision, input/output token counts and `ungrounded_summary` retained despite failure |
| Environment and offline evidence | PASS: installed 50-package dependency closure matches captured versions and declared requirements; all eight FLAN hashes match; every isolated stage recorded zero non-loopback connection attempts |
| Clean environment recreation / full application-stack resource test | NOT RUN; package snapshot matching is not a verified clean installation |

The comparison below uses the **same three existing generated fixtures**, with provisional Codex source inspection, not independent annotation or evidence of generalization. Qwen returned all three short reviews verbatim (11/11/8 words); the model was actually invoked. No unsupported phone detail remained. It preserved both contrasts but provided no compression on these short inputs.

| Fixture | Original FLAN native output (words) | Factuality / coverage | Guarded result |
|---|---|---|---|
| Clear sound / two-hour battery | Original review (11) | Faithful; both points retained | Accepted |
| Good fit / broken zipper | The jacket is great! (4) | Unsupported broad praise; critical downside omitted | Rejected |
| Billing error fixed after three calls | Great service! (2) | Unsupported praise; resolution and three calls omitted | Rejected |

A single proposed FLAN prompt refinement performed worse (including The battery is not working.); it was reverted. The successful original native run was reused after reverting that prompt; it was not rerun merely to obtain different scores. The live guarded fallback was then verified, and a separate real rejected-output check confirmed corrected failure provenance. No new models or sentiment keyword rules were added.

Measurements on the actual Intel Core i7-8665U, 16,985,051,136-byte RAM laptop, two CPU threads, isolated sequential model stages:

| Provider | Cold resource/model load | Warm mean / median | Sampled combined RSS peak | Model storage |
|---|---:|---:|---:|---:|
| Qwen summary | 5.898 s (server-reported load) | 4.566 / 4.566 s | 2.78 GiB | 2,683,396,812 bytes |
| FLAN | 20.682 s (framework + resource initialization) | 0.138 / 0.138 s | 0.67 GiB | 311,099,876 bytes including tokenizer/config/card |

Warm values use two subsequent different fixture reviews, not a broad throughput benchmark. Qwen was retained for those two calls and then unloaded. Memory was sampled every 100 ms across client and Ollama processes; it is not a guaranteed OS high-water mark and RSS sums may count shared pages twice. Model-cold does not mean the OS disk cache was cleared. Live canonical fallback peak was approximately 0.91 GiB combined RSS; the cached DeBERTa snapshot contains 740,192,742 logical file bytes. No full-stack headroom or hosted costs are claimed.

`evaluation/phase4a_remediation_final.json` composes the retained actual observations and explicitly records their sources/reuse, with native FLAN grounding marked FAIL. Original runs, rejected prompt results and the later live fallback/rejection checks remain preserved in `evaluation/phase4a_remediation*.json`. The current acceptance runner writes only `phase4a_acceptance_latest*.json`, so it does not overwrite those historical records. `evaluation/phase4a_environment_lock.json` captures the installed selected dependency closure, Python 3.10.19, platform and spaCy artifact version. The full final `--models` invocation was not repeated after assembling these independently executed stages; the documented entry point runs them together. It deliberately returns nonzero when native FLAN grounding fails, even if inference itself completed.

**Remaining acceptance issues:** native FLAN factuality/coverage on two fixtures; rejection of otherwise valid paraphrases and limited compression under the conservative source-sentence policy; Qwen semantic aspect-mention quality beyond offsets; no independent generalization evidence; clean environment rebuild and full-stack resource headroom not verified. There is no developer approval or Phase 4B/4C work.


## 2026-11-29 summarization freeze and repository maintenance

The active summary path now returns reviews of 15 words or fewer unchanged with status `passthrough` and no provider attempts. Longer reviews route only to Qwen `qwen3.5:2b` via Ollama and accept abstractive string output under schema, nonempty and generous structural-length checks. Qwen failures or unusable output return the original review with status `unavailable` and one failed Qwen attempt carrying sanitized reason/provenance. FLAN-T5-small configuration/assets remain available but no production wrapper invokes it automatically. Legacy string wrappers continue returning a string; `summary_with_llm.generate_summary_result` exposes typed status/provenance. Flask responses retain all prior fields and add `Summary Status` plus sanitized `Summary Provenance`, so passthrough/unavailable output is not presented as generated success.

Focused validation command (Python 3.10.19): `C:\Users\pc\miniconda3\envs\project\python.exe -m pytest tests\test_summary_component.py tests\test_nlp_providers.py --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp`. Result: **37 passed, 2 skipped** (opt-in real FLAN and Qwen tests), one warning because pytest could not write `.pytest_cache`. A sandboxed first attempt could not clean the existing `.pytest_tmp` path due its Windows permissions; the required command then passed with authorized access. Ruff checks passed on the three summary modules and two focused test modules. `summary_component`, `summary` and `summary_with_llm` imported successfully. A local-link scan over root instructions/README and all Markdown under `docs/` found **0 broken links**. No services, model downloads, model inference, benchmarks, or P4B work were run.

The earlier Phase 4A model comparisons and reports above remain historical records. They describe the then-active Qwen-to-FLAN path and source-sentence grounding experiments; the 2026-11-29 runtime freeze supersedes that behavior without rewriting those measurements.

## 2026-11-30 fine-tuned FLAN fallback integration

The developer authorized the public model `vivek-pippalla1427/reviewiq-flan-t5-small`. `huggingface_hub` verified it is public (`private=False`) at commit `e2556293d612b3b5fb3cc1f1d6037649b0416a3e`. The repository contains a 307,867,048-byte `model.safetensors`, T5 config, SentencePiece/tokenizer files, `generation_config.json`, and a 28-byte README containing only the Apache-2.0 license. The model config specifies `T5ForConditionalGeneration`, d_model 512, 8 encoder/decoder layers, d_ff 1024, and `n_positions=512`. Its `task_specific_params.summarization` specifies prefix `summarize: ` and `max_length=200`, `min_length=30`, `num_beams=4`, `early_stopping=true`, `length_penalty=2.0`, and `no_repeat_ngram_size=3`. `tokenizer_config.json` sets max length 512 and right-side truncation; the runtime does not truncate and rejects an input exceeding 512 tokens. The README does not document training-time prompt or generation settings, so no such settings are claimed beyond the checkpoint config.

Transformers 4.57.3 plus CPU PyTorch 2.9.1 and SentencePiece 0.2.1 loaded the actual checkpoint. `AutoTokenizer`/the fast tokenizer fails on the checkpoint's list-valued `extra_special_tokens` with `AttributeError: 'list' object has no attribute 'keys'`; the slow `T5Tokenizer` loads from `spiece.model` with the repository's special-token map. The existing Linux worker target built successfully with its predeclared NLP dependencies; no dependency changes were required. The pinned snapshot was cached in the existing Hugging Face cache, already mounted read-only in Compose. No model weights were added to Git or the Docker image.

Behavior is Qwen-primary, optional FLAN fallback, with both providers skipped for reviews of 15 words or fewer. Fallback attempts carry provider, model, pinned revision, generation config/prompt hash, selection role, usage and failure provenance through the existing model-run persistence. Both failures return the original review with unavailable status. The summary component logical version is `summary-3`; existing result versions remain append-only and source text remains immutable. Set `REVIEWIQ_SUMMARY_FLAN_ENABLED=false` to disable the fallback.

**Focused independent validation:**

- `tests/test_summary_component.py tests/test_nlp_providers.py`: **41 passed, 2 skipped** (opt-in real FLAN and Qwen tests).
- `backend/tests/test_phase4c.py::test_partial_retry_checkpoints_and_unavailable_summary` and `::test_flan_fallback_persists_model_identity_and_keeps_source_immutable`: **2 passed** against isolated PostgreSQL/Redis. Verified retry behavior, actual fallback provider/model/revision persistence, prompt/config provenance, immutable source text and append-only summary versions.
- Targeted Ruff check and format check: **passed**. Targeted `mypy app/enrichment.py`: **passed**.
- The final opt-in local CPU smoke test passed: **1 passed**. A separate inference in the built Linux Compose worker also passed offline on CPU and reported the pinned revision, 21 input tokens and 31 output tokens.

The Linux smoke output repeated the battery-drain point; this single compatibility run is not evidence of factual reliability or a new quality evaluation. User-reported ROUGE values remain: original FLAN-T5-small 20.08/5.86/15.86 and fine-tuned model 39.22/14.53/30.88 (ROUGE-1/2/L). They were not reproduced and ROUGE alone does not establish factual reliability. No full benchmark was repeated.

**End-to-end P4C validation (2026-11-30):** An isolated Compose project exercised the FastAPI enrichment endpoint, Phase 3 RQ queue/reconciliation, Linux worker, NLP pipeline, and PostgreSQL persistence. The job used existing ABSA/BiLSTM fixture checkpoints; the worker's BiLSTM path guard was satisfied by a validation-only mounted placeholder, so neither sentiment model was run. Qwen was directed to an unavailable local endpoint. The worker then loaded the actual cached fine-tuned FLAN checkpoint and completed CPU inference; no model download or repeat quality benchmark was performed.

The first execution exposed an incomplete validation fixture: its successful BiLSTM checkpoint lacked the required successful `model_runs` reference, so the database rejected final prediction finalization. The isolated test database was corrected with a fixture model-run record and the same job was retried. This was a fixture correction, not an application code change. The retry reused the already successful component checkpoints, so it did not execute another FLAN inference.

Final database evidence: enrichment job `e410bafa-8cbc-4480-9dd3-6defaaaa901a` succeeded (attempt 4, retry cycle 1); exactly one prediction (`result_version=1`, outer pipeline `review-nlp-e2e-v1`) and one summary were persisted. The summary has logical pipeline version `summary-3`. Its model-run chain records failed primary Ollama model `qwen3.5:2b`, followed by successful Transformers model `vivek-pippalla1427/reviewiq-flan-t5-small` at pinned revision `e2556293d612b3b5fb3cc1f1d6037649b0416a3e`; the summary references the successful fallback run. The original source review text remained byte-for-byte unchanged. A duplicate RQ delivery for the succeeded job completed without adding prediction, summary, or model-run rows (counts remained 1, 1, and 3 respectively, including the fixture sentiment run). The generated summary repeated the battery point; this compatibility run is not a quality claim.

All Compose services, database and Redis volumes were isolated under project `reviewiq-p4c-e2e`; cleanup is being performed only for that project. This validation establishes the requested fallback and persistence path. It does not rerun actual ABSA/BiLSTM inference or establish model quality. P4C remains pending developer review; no P5 work was started.

## Phase 4B verification (2026-11-29)

**Codex implementation verification; pending developer review.**

1. **Artifact safety & contract audit (Conda Python 3.10.19, `tensorflow 2.20.0`, `keras 3.12.0`):**
   - `best_model.keras` SHA-256 `eebc71150f98e0d7384004e0f5bf2be7bede584f2418931a256c7a3ba2d70e54`, Keras 3.8.0 zip containing only built-in `Sequential` layers (`InputLayer` `[None, 320]`, `Embedding` `input_dim=10000`, `Bidirectional(LSTM)`, `BatchNormalization`, `Dropout`, `Dense(1, sigmoid)`).
   - `tokenizer.pkl` SHA-256 `87f8d24de055975081c427a2d298914fb3727abc702145627720d163efa190aa`; `pickletools.genops` (6,157,740 opcodes) confirmed zero `GLOBAL`/`INST` opcodes and only 4 `STACK_GLOBAL` targets (`keras.src.legacy.preprocessing.text.Tokenizer`, `collections.OrderedDict`, `collections.defaultdict`, `builtins.int`); verified `num_words=10000`, `oov_token='<OOV>'` (ID `1`), `document_count=560000`.
2. **Backend static checks & focused unit/FastAPI tests (`backend/` locked `uv` venv, Python 3.10.19):**
   - Commands from `backend/`: `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, `uv run --locked mypy app verify_compose.py`, and `uv run --locked python -m pytest -q -rs --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp tests/test_foundation.py tests/test_phase4b_sentiment.py`.
   - Results: Ruff lint `All checks passed!`, Ruff format `27 files already formatted`, mypy `Success: no issues found in 20 source files`, pytest **14 passed, 1 warning in 1.64 s** (7 foundation regression tests + 7 P4B tests covering `.keras` trust checks, `SafeTokenizerUnpickler` exploit blocking, preprocessing/320-token post-padding/truncation, lazy reuse, binary threshold mapping, dominant vs minor opposing polarity, balanced/substantial mixed resolution, no-aspect/ABSA-failure fallback, BiLSTM unavailable path, and FastAPI dependency injection/response serialization).
3. **Real BiLSTM artifact verification (Conda Python 3.10.19 CPU, `TF_ENABLE_ONEDNN_OPTS=0`):**
   - Verified bit-for-bit `pad_sequences_post(..., 320)` parity with `tensorflow.keras.preprocessing.sequence.pad_sequences(..., maxlen=320, padding='post', truncating='post')` on a 350-token input.
   - Observed `BiLSTMPredictor` outputs: positive sample `model_score=0.99267578125` (`positive`), negative sample `model_score=0.0009508132934570312` (`negative`), contrast sample (`"The sound is clear but the battery lasts only two hours."`) `model_score=0.2342529296875` (`negative`), resolved via `OverallSentimentService` with opposing sound/battery aspects to `mixed` (`absa_substantial_opposing_evidence`). Observed single-call CPU latency ~4.78–5.37 s/review after load.
   - **Limitations / NOT RUN:** Database/Postgres/Redis integration tests (`test_phase2.py`, `test_phase3.py`) were not re-run since schemas and ingestion behavior were unchanged; held-out BiLSTM quality evaluation remains gated on unavailable original training subset and human-annotated benchmarks (P8).


## Colab dataset generator offline verification (2026-11-29)

Created `notebooks/ReviewIQ_Dataset_Generator.ipynb` using nbformat 5.11.1 in Conda `project` Python. nbformat schema validation and compilation of all 12 code cells (excluding the Colab pip magic) passed. A temporary local harness executed the notebook helper functions against the actual inputs and simulated provider responses; no external AI API calls were made.

- CSV: all 400,000 records parsed as UTF-8, headerless, three columns; polarity 1/2 each 200,000; no malformed or empty bodies; 83 duplicate bodies removed from the sampling pool only.
- Claude: 100 valid records, unique IDs and bodies, no overlap with the raw CSV; extra `category` is explicitly omitted from exports, preserving original ID/review/summary values.
- Passed actual-file sampling/reproducibility, all six polarity/length strata, saved-sample reuse, overlap rejection, malformed/missing/duplicate/unknown IDs and empty summaries, partial-response retries, provider-switch resume, append protection, torn UTF-8 final-line backup/recovery, missing newline repair, complete corruption/source mismatch rejection, bounded HTTP 429 retries, fatal HTTP 401 stop, and invalid-output stop.
- Simulated final export passed: 4,000 training (3,900 real + 100 synthetic), 500 validation real-only, 500 test real-only; 5,000 unique IDs and exact review bodies; exact three-field schema; identical rerun accepted and differing exports refused. Simulated artifacts were temporary and were not saved as real annotations.
- Source SHA-256 unchanged before/after: CSV `6ac6d882446c84adf0d3ce02ac7798e7932cb0a440ca683195e303d59c3f065e`; Claude `97780c974adf0b174194ce7740194f51ec9ee4d73b922c6fd49ee63dceb58119`.

Not run: Colab Drive/Secrets integration, live Gemini/Groq generation, semantic quality evaluation, model inference/training, backend regression tests (backend unchanged). SDK usage was checked against official Google Gen AI and Groq documentation. Model availability/free-tier limits remain account-dependent.

## P4C Windows RQ runtime investigation ? 2026-11-29

Focused native Windows capability probes against installed backend RQ 2.3.3 reproduced three failed runtime requirements: `UnixSignalDeathPenalty.setup_death_penalty` raises AttributeError for SIGALRM; `SpawnWorker.wait_for_horse` raises AttributeError for os.wait4; `SpawnWorker.kill_horse` raises AttributeError for os.killpg. Probes used an inert dummy horse ID and executed no jobs or process termination. Source inspection also found os.setpgrp in the spawned-child startup code. No production files or RQ dependencies were patched. The candidate is rejected for native Windows under the current dependency lock.

Read-only Docker context/container inspection outside the sandbox could not connect to the desktop-linux engine pipe. TCP checks found localhost:5432 reachable without establishing PostgreSQL identity/authentication; 6379, 55432 and 56379 unreachable. No services were started. Conda metadata inspection found all eleven backend production dependencies absent; TensorFlow declares Python >=3.9. No dependency packages were installed or replaced.

P4C integration tests, actual job retry/recovery/shutdown, database authentication, upload sharing with a host process and TensorFlow child inference: NOT RUN because the required worker strategy failed. No completed P4A/P4B tests, model benchmarks, or model inference were repeated. The proposed existing Linux-worker alternative and approval boundary are recorded in PHASE_STATUS.md.

## P5 embedding adapter verification - 2026-11-30

The developer authorized the official `sentence-transformers/all-MiniLM-L6-v2` checkpoint. Hugging Face resolved revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, cached locally. `backend/app/embeddings.py` reuses Transformers/PyTorch with masked mean pooling and L2 normalization, lazy process-keyed caching, offline runtime loading, identical document/query encoding and finite/nonzero 384-dimensional validation. No dependency was added. Actual CPU inference on two short texts returned dimensions [384, 384] and squared norms approximately 1.0. Focused embedding tests: 6 passed (pytest cache permission warning); targeted Ruff and mypy passed. An initial smoke invocation from the repository root imported legacy app.py instead of the backend package and failed; the successful invocation used backend/ as its working directory.

P5 is incomplete: ingestion, indexing, grounded generation and Linux worker integration are not yet implemented or validated. The checkpoint sentence_bert_config.json specifies max_seq_length=256, while BUILD_PLAN section 14 specifies 300-500-token chunks. The adapter currently rejects over-limit inputs instead of silently truncating them. Resolve this chunking contract before document integration; smaller chunks or separate embedding windows require an explicit documented choice. This is not P5 acceptance evidence beyond the embedding adapter.

## P5 chunking verification - 2026-11-30

Actual pinned tokenizer tests in backend/tests/test_phase5_chunks.py: 4 passed, with one pytest cache permission warning. Used Conda project Python with --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp. Covered 2,000-token source coverage, 32-token overlap, deterministic output, page provenance, version-sensitive identities, sentence boundaries, special-token accounting, and Unicode/wordpiece length checks. Targeted Ruff and mypy passed. No embedding inference or completed phase tests were repeated. This is standalone chunker evidence; P5 ingestion, PostgreSQL retrieval, approval lifecycle, grounded generation and end-to-end acceptance remain unimplemented/unverified.

## Phase 5 document ingestion and grounded RAG - 2026-11-30

Implementation uses the existing P3 ledger, private upload volume, RQ queue, PostgreSQL/pgvector and FastAPI authentication. Added bounded PDF/DOCX/TXT extraction, immutable version allocation and upload checksums, admin approval/revocation, atomic chunk/index persistence, failed-job retry, scoped vector and English FTS retrieval with deterministic deduplicated union, persisted retrieval evidence and cited Qwen answers or explicit abstention. Migration 0004_documents adds documents, document_chunks (vector(384), HNSW cosine and GIN FTS indexes) and retrieval_runs. Categories: manual, policy, warranty, troubleshooting, faq. Replacements retire older versions only after successful indexing; approval is separate. Retrieval excludes unapproved, retired, expired, future-effective and wrong-product sources. Product-less queries use global sources only. The stored source uses the existing opaque UUID storage key, whose internal .csv extension does not change the original document bytes or filename metadata.

Dependencies: only pypdf was added to backend dependencies (locked to 6.21.4). DOCX uses standard-library ZIP/XML parsing. The API image includes the existing torch 2.9.1+cpu and transformers 4.57.3 versions for lazy query embeddings, without the worker's TensorFlow/spaCy dependencies. The existing worker retains its NLP dependency set. Both use the same read-only model cache. No checkpoint was downloaded during this phase continuation. Approved MiniLM revision remains 1110a243fdf4706b3f48f1d95db1a4f5529b4d41; cached model.safetensors SHA-256 is 53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db.

New focused validation: 9 extraction tests and 7 citation/abstention tests passed (16 distinct unit cases, run incrementally as added). Three PostgreSQL-backed P5 integration tests passed using existing isolated-database fixtures and mocked model outputs. Verified both retrieval paths and union deduplication, product exclusion, approval control, immutable historical chunks, upload replay and duplicate job delivery, failed-document retry, actual HNSW/GIN index definitions, future/expired/revoked exclusions, pre-generation abstention, and separate successful/failed LLM-call provenance. Targeted Ruff lint/format passed for 12 changed files; targeted mypy passed for 8 application files. Warnings: pytest cache directory permissions in sandbox and an existing Starlette/AnyIO deprecation. Completed embedding/chunker and P4 tests were not rerun.

Real end-to-end: isolated Compose project reviewiq-p5-validation exercised authenticated FastAPI upload -> P3 RQ -> Linux worker -> actual cached CPU MiniLM -> PostgreSQL -> approval -> both retrieval paths -> real qwen3.5:2b generation. Job e11aeecc-c91b-4e73-9b6c-b82d6a481d27 succeeded with one document, one 384-dimensional chunk and one embedding batch run. Duplicate RQ delivery finished without adding rows or model calls. Original uploaded file and persisted source hash remained cc6113727cd3d85ee037394849e436aaf2647e6c88cfce7b4e2feca733ba12af. The supported charging question returned 'Connect the headphones to the supplied USB charger for two hours.' with the actual persisted chunk citation; unsupported six-month refund eligibility returned insufficient_evidence. See P5_LIVE_EVIDENCE.json for IDs, citations and outputs. Initial supported generation abstained; simplifying model context to source passages and citation IDs fixed that observed failure. Only the failed answer check was retried, followed by the required unsupported question. This is a compatibility/functional sample, not general model-quality evidence.

Docker initially reported the desktop-linux engine pipe missing. Starting the existing Docker Desktop installation resolved it; final isolated API, worker, PostgreSQL and Redis containers were healthy. No new service or queue was introduced. Cleanup removes only this validation project's resources and temporary configuration; pre-existing data is preserved.

Limitations: no OCR; scan-only/blank PDF pages fail explicitly; DOCX/TXT page numbers are unavailable rather than invented. English FTS and the approved English-first embedding baseline are used. Citation validation proves membership in authorized retrieved evidence, not semantic entailment of every generated assertion; broader quality and adversarial evaluation remain necessary. No RRF/reranking or P6 work. P5 acceptance remains a developer decision.

Validation cleanup completed: only reviewiq-p5-validation containers, network and volumes were removed, along with the temporary JWT/environment and override files. The host checkpoint cache and all other user data were preserved. The final minimal API embedding runtime passed an actual retrieval query after its build. Validation set REVIEWIQ_NLP_ENABLED=false only in the isolated worker override to avoid invoking unrelated P4 components; document jobs used the ordinary RQ worker. Final source contains a subsequent input-metadata guard (rejecting blank/NUL keys and NUL filenames), which passed static checks; that guard does not change the successful live fixture path.

## Phase 6 focused verification - 2026-12-01

Existing backend Python 3.11.14 is usable outside the filesystem sandbox. Earlier sandbox reports of a missing Python interpreter were access-related; no environment reinstall was necessary.

Executed with backend/.venv/Scripts/python.exe:
- Ruff check of analytics.py, review_retrieval.py, intelligence.py, enrichment_api.py, main.py, worker.py, migration 0005_review_search.py and both new Phase 6 test files: PASS.
- Ruff format on changed Python files: applied; no unrelated formatting requested.
- Targeted mypy on the six affected application modules: PASS, no issues in 6 source files.
- pytest -q -rs tests/test_phase6.py tests/test_phase6_integration.py --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp_p6: 20 passed, 5 skipped, 1 Starlette/AnyIO deprecation warning (1.39 seconds final run). Skips are the five PostgreSQL integration cases; REVIEWIQ_TEST_POSTGRES_PORT, REVIEWIQ_TEST_REDIS_PORT and test password are not configured. Docker Desktop Linux engine pipe was unavailable. No database migration was applied.
- git diff --check: PASS (Git emits expected LF-to-CRLF notices).

Unit coverage: fixed routing grammar, unsupported SQL-like questions, active role guards, bound search filters, deterministic ordering/page limit, frozen DTO/filter validation, citation membership, empty-evidence abstention, provider-offline SQL-only requests, and incorrect generated numbers/offline provider preserving typed SQL values. Written but NOT executed database cases: hand-calculated overview/aspect/category/trend/product totals, injection filter, zero/unknown/exclusive date boundaries, independent vector/lexical/union scope, deterministic order and persisted-hit identity. These tests must not be reported as passed.

Remaining verification: real migration/query execution, live indexing/provider flow, baseline Recall@5/MRR@10, and independent developer review. Indexing currently requires an explicit bounded worker command (not automatic ingestion dispatch). Trends return sparse UTC buckets. No Phase 4/5 acceptance suite was rerun. No completion/acceptance claim is made.

## Phase 6 isolated integration verification - 2026-12-01

Docker Linux 29.9.3 available. No REVIEWIQ_TEST_* variables initially configured. Used cached pgvector/pgvector:0.8.0-pg16 in a newly created disposable container with random localhost port and credential. Existing live_config fixture created fresh reviewiq_test_<uuid> databases only; migrations through 0005_review_search were applied only there. No existing development/production database was targeted.

Actual results:
- Five previously skipped tests in test_phase6_integration.py: 5 passed, 1 existing Starlette/AnyIO warning, 6.24 seconds. Includes SQL totals/percentages, categories, time windows, empty/unknown semantics, vector/lexical/union scope and persisted-hit checks.
- Existing cached worker image, current source mounted read-only, pinned Hugging Face cache mounted read-only, HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1: actual worker index-reviews command indexed 4 fixture reviews; repeated invocation indexed 0. Stored vectors: 4 rows, min/max dimensions 384/384. No model downloads.
- Actual cached MiniLM query embeddings plus PostgreSQL vector, lexical and union queries each returned 3 scoped reviews for product A, excluding product B. Returned hits matched persisted retrieval_runs JSON. Support role was rejected with 403.
- SQL-only question with Ollama URL pointed to unavailable localhost port: answered, total_reviews=3, no model_run_id.
- First mixed request exposed model_runs_llm_lineage violation: missing prompt_hash. Fixed intelligence.py to hash the exact shared prompt and persist SHA-256 at model-run creation. No schema or algorithm changes.
- New focused database regression test with deterministic explanation fixture: 1 passed, 1 existing warning, 2.87 seconds. Verified successful model-run prompt hash/status, total=3 and citations belonging to the persisted retrieval run. This uses a provider fixture, not actual LLM generation.
- Real Ollama mixed attempt after fix: insufficient_evidence, preserved SQL total=3, zero citations; retrieval run 682ba178-2bb5-4f29-b586-eb5bcc25d2e3 (disposable test evidence). Minimal source text was 'battery complaint'. This is a valid abstention, NOT a successful live cited explanation.
- Ruff check and format on the fix/test passed; targeted mypy intelligence.py passed; git diff --check passed. Completed unit suites and Phase 4/5 acceptance suites were not rerun.

No retrieval benchmark runner was found among backend/scripts/docs filenames. No Recall@5/MRR@10 or relevance-quality claim is made. Successful actual-provider mixed explanation with richer supporting fixtures remains unverified. Temporary harness/credential files and disposable container were removed; test databases existed only inside that container. The first harness cleanup encountered an open pooled connection; this was corrected for the retry and the disposable container removal eliminated the earlier test database too. Phase 6 awaits developer approval.

## Phase 6 final acceptance review — 2026-12-01

This entry supersedes the earlier benchmark-gap finding above. It does not approve Phase 6. Existing PostgreSQL integration and live indexing evidence was reused as listed in the earlier Phase 6 entries; those suites were not repeated. The benchmark used a separate new ephemeral PostgreSQL container and the frozen synthetic corpus. No existing development database was connected or changed.

### Acceptance checklist

| BUILD_PLAN §23 acceptance/checklist | Result | Evidence |
|---|---|---|
| Exact frozen SQL totals and percentages; immutable typed fields | **PASS** | Earlier isolated integration run: five PostgreSQL tests passed, including hand-calculated counts, negative denominator/percentage, empty/unknown windows and product comparisons. Earlier database regression verified mixed SQL total `3`. Unit coverage verifies frozen DTO serialization. |
| Generated or unavailable prose cannot alter displayed numeric fields | **PASS** | `test_mixed_numbers_remain_sql_owned` covers fabricated `999` prose and provider offline while typed total and numeric text remain `3`; SQL-only provider-offline test passed. Exact endpoint code returns deterministic `numeric_text` from `Metrics`; it does not parse prose. |
| Wrong-product leakage is zero for vector and lexical paths | **PASS** | Earlier isolated integration run exercised vector, lexical and union with product A, asserted all three hits were A, and rejected a support-role request with 403. New four-query benchmark recorded zero product-filter violations for all three methods. |
| Seeded pgvector-only and FTS-only searches work | **PASS** | Earlier integration run returned three scoped persisted hits independently for vector and lexical. New benchmark executed four queries per method against real PostgreSQL 16.10/pgvector 0.8.0 with cached MiniLM. |
| Union is deterministic, deduplicated, and Recall@5/MRR@10 are recorded | **PASS** | New runner repeated each union query; all four outputs were identical, duplicate-hit count was zero, and Recall@5/MRR@10 are in `PHASE6_RETRIEVAL_BENCHMARK.json`. Aggregate scores: vector `1.00 / 1.00`, FTS `0.25 / 0.25`, union `1.00 / 1.00` (Recall@5 / MRR@10). Small synthetic set; descriptive only. |
| Numeric question works with provider offline | **PASS** | Earlier live isolated check answered SQL-only request with Ollama pointed to an unavailable localhost port, total `3`, and no model-run ID. |
| Unsupported metric refuses; no arbitrary SQL execution | **PASS** | `test_routing` and `test_unsupported_does_not_access_database` cover SQL-like and unsupported questions; fixed catalog and bound values are used. |
| Mixed live Ollama answer cites actual review IDs and preserves SQL metrics | **NOT VERIFIED** | One Qwen `qwen3.5:2b` mixed invocation ran with four persisted product-scoped hits and model-run status `succeeded`. It persisted provider/model/prompt version/hash and retrieval-run IDs (`b83e9a19-de0b-405a-ac27-88fddea02bab`, `9653b374-e3d4-420f-9501-e7024867fc4d`). The benchmark runner then failed while reading environment metadata before saving the API response. No second provider call was made. Therefore returned qualitative text, citations, and numeric response fields from this invocation are unavailable; candidate hit IDs do not prove which IDs the model returned. |
| Citation membership, persisted traceability, and explicit abstention | **PASS** for deterministic behavior; **NOT VERIFIED** for this live response | Existing P6 PostgreSQL regression verified citations belong to the persisted retrieval run. Unit tests reject unknown citations and verify empty retrieval returns `insufficient_evidence` without calling the provider. Actual live response citation membership is unavailable for the reason above. |
| No generated SQL execution / no RRF or reranking | **PASS** | Fixed catalog routing; implementation and new benchmark use vector, FTS, and the existing deterministic union only. No RRF/reranker code was added. |

### New benchmark evidence and commands

- Added frozen fixture `backend/scripts/phase6_benchmark_fixture.json` (10 synthetic reviews, four hand-authored queries/relevance sets; two products) and reproducible runner `backend/scripts/phase6_retrieval_benchmark.py` with a local MiniLM sidecar `backend/scripts/phase6_embedding_sidecar.py`.
- Final measured run used top 10 retrieval for a valid MRR@10, calculated Recall@5 from the first five, and repeated union queries to verify stability. On a fresh disposable DB it indexed 10 reviews using `sentence-transformers/all-MiniLM-L6-v2` revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; a repeat run added zero rows. Runtime evidence: PostgreSQL 16.10 / pgvector 0.8.0, runner Python 3.11.14, and embedding Python 3.10.19 / PyTorch 2.9.1+cpu / Transformers 4.57.3.
- Results and hashes: [PHASE6_RETRIEVAL_BENCHMARK.json](PHASE6_RETRIEVAL_BENCHMARK.json). Dataset SHA-256 `2d3522eca2f991279883f6d10f895d7be75d9505d70134b21c7e9bc1e06e588f`; config SHA-256 `62d7119cb68420da1affcb917643729bf934984359a2dacdce4f9c7883217c1f`.
- Focused checks: `uv run --locked ruff check scripts/phase6_retrieval_benchmark.py scripts/phase6_embedding_sidecar.py` — PASS; `uv run --locked ruff format scripts/phase6_retrieval_benchmark.py scripts/phase6_embedding_sidecar.py` — formatted; Python `compileall` — PASS on both scripts. The benchmark itself completed with the output artifact above.
- No Phase 4/5 suite or full test suite was repeated. No schema/application behavior changed. Existing isolated DB and backup evidence was reused.

### Remaining acceptance blocker

The benchmark requirement is now met, and deterministic acceptance checks remain green. Developer review still needs a captured live mixed response to verify returned citation IDs and response metric fields, or to classify a model abstention against the four retrieved hits. Phase 6 remains pending approval.

## Phase 6 live-response capture follow-up - 2026-12-02

Added `--live-only` to `backend/scripts/phase6_retrieval_benchmark.py`: it prepares/indexes the frozen fixture but skips all four-query retrieval benchmark loops. The runner now atomically writes the actual API response immediately after `ask()` returns, before retrieval trace lookups or aggregate environment/report metadata. The live-only path also omits empty benchmark averages. Ruff check and format passed. Host Python bytecode compilation could not run because the local uv Python shim target is missing; no tests or retrieval benchmark were run.

Exactly one mixed SQL+RAG request was made against a newly created disposable PostgreSQL 16.10/pgvector 0.8.0 container and local Ollama `qwen3.5:2b`; the retrieval benchmark was not rerun. The persisted model run `4557ba20-04a7-44b0-8278-8ca770d8094f` has status `succeeded`, with prompt version/hash recorded. Retrieval run `77475a01-74ad-4377-b3d5-117482000c32` contains four scoped hits and four candidate citation IDs. However, the response artifact was absent, so the generated answer, API response status, returned citation IDs, and returned metric DTO remain unavailable. The candidate IDs do not prove which citations the response returned. Read-only SQL over the disposable fixture independently yielded total_reviews=4, negative_reviews=3, negative_percentage=75.00%; SQL authority of the *response fields* therefore remains unverified. Evidence and explicit gaps are in [PHASE6_LIVE_RESPONSE.json](PHASE6_LIVE_RESPONSE.json). No second provider call was made. The capture-path fix was made after observing this failure and was not exercised against another live response due the one-call constraint. Phase 6 remains on HOLD pending a reviewable captured response.

## Phase 6 targeted abstention changes - 2026-12-02
Clarified mixed-answer prompt and rejected contradictory abstention payloads. Only tests/test_phase6_abstention.py executed: 6 passed using host backend Python. Cached API image lacked pytest; that attempt ran no tests. One direct live request with 150-second timeout returned HTTP 200, insufficient_evidence, empty qualitative_text and citations. SQL fields remained 4 total, 3 negative, 75 percent negative. Full response: .pytest_tmp/phase6_prompt_fix_response.json. Model run b7345596-0777-492f-be3d-d6d1ab9b3675 succeeded; retrieval run 5e163e55-04b8-4814-ac02-2f71e82851bc contained four hits. Prompt change did not resolve live abstention. No retry, benchmark, unrelated tests, persistent DB changes, commit or push. Disposable services removed; developer approval pending.

## Phase 6 raw-provider diagnosis - 2026-12-02
One controlled mixed request: HTTP 200; raw Ollama message.content explicitly contains insufficient_evidence, empty answer, empty citations. done=true; done_reason=stop; no thinking field; eval_count=28 with num_predict=1024; prompt_eval_count=392. All four synthetic excerpts and citation IDs were sent. SQL response remains 4/3/75 percent. Parsing, thinking-field substitution, truncation and contradictory validator normalization are excluded for this call. Why the model chose abstention remains unconfirmed; generic question omits typed aspect scope. Only fixture-restricted diagnostic launcher and focused capture tests added; no production behavior change. Two new test cases attempted once but both errored during tmp_path setup (WinError 5, host pytest temporary directory); neither test body ran. Earlier six tests not repeated. Full artifacts: PHASE6_RAW_OLLAMA_DIAGNOSTIC.json, PHASE6_DIAGNOSTIC_HTTP.json, PHASE6_DIAGNOSTIC_RETRIEVAL.json. Disposable services removed. HOLD; no further generation or tuning performed.

## Phase 6 aspect-context diagnostic - 2026-12-02
Passed 6 focused tests using backend/.pytest_tmp_phase6_writable. One live mixed request with explicit aspect=battery and 150s timeout returned HTTP 200 but still insufficient_evidence; answer/citations empty. Captured raw Ollama output shows JSON status insufficient_evidence, done=true, done_reason=stop, eval_count=28, no thinking field. Captured user message includes aspect and all four retrieved excerpts/IDs. SQL response is 4 total, 3 negative, 75%; persisted retrieval run bb663aea-dca2-4ede-b452-9f823c9b0c60 has four scoped hits. Raw: PHASE6_RAW_OLLAMA_ASPECT_DIAGNOSTIC.json; HTTP: .pytest_tmp/phase6_aspect_fix_http.json. This fix did not resolve model abstention; HOLD. Disposable services removed.

## Phase 6 qwen2.5:3b comparison - 2026-12-02
One live request through the fixture-only diagnostic override used qwen2.5:3b with unchanged prompt/evidence/parameters. HTTP 200; answer generated and all four returned citation IDs belong to retrieval run 2a464c3e-5780-410c-ade1-865757ebe305. SQL fields match 4 reviews, 3 negative, 75%. Content fails grounding: it calls the clearly negative frequent-recharge review positive and includes prohibited theme counts. Raw provider capture: PHASE6_RAW_OLLAMA_QWEN25_DIAGNOSTIC.json; HTTP: .pytest_tmp/phase6_qwen25_http.json. Diagnostic model-run row remains hardcoded qwen3.5:2b despite qwen2.5 request; use raw request as authoritative. Disposable DB/services removed. No benchmark/tests/config changes. Phase 6 HOLD.


## Phase 6 database-first qualitative verification

36 focused analytics, evidence, validator and PostgreSQL integration tests passed. Three authenticated FastAPI TestClient requests used disposable PostgreSQL/pgvector, Redis, local pinned MiniLM and real qwen2.5:3b. Full responses, persisted hits and provider envelopes are in phase6_redesign/. All returned HTTP 200 and answered. Compared each quotation with its original and checked membership of every consulted and cited review.

| Case | Total / negative / percent | Consulted / cited | Observed evidence |
|---|---|---|---|
| Headphones, battery | 4 / 3 / 75 | 4 / 2 | Commute shutdown and all-day charge with accurate indicator |
| Speaker, battery | 2 / 1 / 50 | 2 / 2 | Frequent charging and playback for many hours |
| Headphones, comfort | 1 / 0 / 0 | 1 / 1 | Soft cushions during long calls |

All selected text was supported. The short battery answer omits two other negative observations from the consulted list. Stored fixture labels are synthetic. The live renderer surrounded quotes with literal question marks, corrected afterward to ordinary quotation marks. No second generation for that display correction. Prior retrieval benchmark evidence reused.

## Phase 7 support verification - 2026-12-02

Final Phase 7 focused run passed 7 tests against disposable PostgreSQL/Redis. A prior combined run passed 7 tests (4 support scenarios and 3 P5 integration regressions). Later additions were verified in the final Phase 7 run. Scoped Ruff checks passed after import formatting. Mypy passed for app/support.py and app/ingestion_api.py. Pytest reports one upstream AnyIO deprecation warning.

A bounded live workflow passed with real PostgreSQL/pgvector, local pinned MiniLM and three real qwen2.5:3b calls. Authenticated TestClient requests covered generated draft -> linked human edit -> approve, and separate generated draft -> reject -> linked regeneration -> approve. One concurrent approval race produced 200 and 409. Full text, citations, linked revisions, actor decisions, exact text hashes and audit references are saved in phase7/live_workflow.json. These were test-driven decision events, with developer acceptance still pending.

The actual first draft read:

> Thank you for letting us know.
>
> For battery drain, fully charge the headphones and restart them.
>
> Battery problems may be reviewed by a support agent. A refund or replacement requires human review.
>
> Could you share what you have already tried?

Both factual paragraphs exactly match the approved retrieved documents. All three generated drafts used those passages. No refund eligibility or execution was inferred. Rejected text and decision remained immutable after generation of its child. Support tests disable Phase 6 service entrypoints. An additional migration test installs 0006_support without the Phase 6 review index.

Live capture preceded the later intake audit, order guards, reservation recovery and response alias additions. Those changes were checked by focused automated tests and static checks, without additional model calls. The historical Docker-based P3 suite was not rerun. Its migration assertion was adjusted to validate the P3 and current-head schema separately.

Limitations include bounded exact-passage drafting, constrained human edits, simple English keyword classification/applicability, and no automatic cleanup of unknown model outcomes after process termination. Detailed contracts are in ../development/PHASE7_SUPPORT.md. At this intermediate report, Phase 7 was pending developer review; acceptance was granted later on 2026-12-02 as recorded below.

Five additional PostgreSQL warranty cases passed, bringing focused Phase 7 coverage to 12 passing cases across targeted runs. Cases cover valid coverage, expired coverage, missing dates, wrong-product orders and ambiguous references. Even the valid case only creates an awaiting draft and no approval.

## Phase 8 implementation and verification - 2026-12-02

Implemented the frozen `core_regression_v1` offline scorers and synthetic fixtures; PostgreSQL `evaluation_runs` migration; authenticated submit/list/get and monitoring endpoints; the `kind=evaluation` Redis/RQ worker and shared-ledger reconciliation; prompt registry; and call-level provider usage/latency/status/error recording for knowledge, intelligence and support attempts. Evaluation jobs run the whole suite on retries, mirror the shared job state, and never create ingestion record rows or increment import counters. No model, dependency, hosted judge, or dashboard was added.

One authenticated POST submitted the frozen suite. Redis queued the linked `kind=evaluation` job and an RQ worker consumed it. The linked job and `evaluation_runs` row both reached `succeeded`; the run persisted 48 cases, 48 passed, zero failed, actual metrics, environment and hashes. Job ID: `99b6970a-c814-4dd2-8e1f-a12f777e2061`. Evaluation run ID: `24caf15a-6630-4139-a740-f5e2c10f4d34`. The run used a uniquely named disposable database that was dropped by the test fixture after assertions. Actual scores and hashes are in [the baseline](PHASE8_BASELINE.md) and [model card](../ai/MODEL_CARD.md).

Measured deterministic results: ticket classification 9/9 and policy applicability 5/5 on synthetic labels; order guards 5/5; citation cases 4/4; retrieval 12/12 query-method invariants using saved Phase 6 synthetic evidence; answer coverage proxy 2/4 consulted themes; SQL correctness 12/12, including a known-review denominator of 4. These are frozen fixture/regression results, not production accuracy estimates. Independent human quality assessments remain pending as shown in the run metrics.

Validation commands and results:

- `uv run --locked ruff check .` — PASS.
- `uv run --locked ruff format --check .` — PASS (66 files already formatted). The four previously flagged Phase 6/7 files received formatting-only changes.
- `uv run --locked mypy app verify_compose.py` — PASS, no issues in 37 source files.
- `uv run --locked python -m pytest -q -rs -p no:cacheprovider tests/test_phase8.py` against disposable PostgreSQL/Redis — **14 passed, 0 skipped**, one upstream AnyIO deprecation warning.

Integration assertions verified NOT NULL/unique/FK/kind constraints, concurrent duplicate rejection, linked job/run state, retry and terminal failure mirroring, zero ingestion counts and records, and authenticated history/monitoring. The deliberately invalid citation was rejected; an injected resolver that incorrectly accepted it produced a failed regression case. Provider success and failure attempts each persisted provider/model, prompt version/hash, provider-reported token counts, locally measured latency, status and sanitized error. See the captured mocked-provider DB trace in [`PHASE8_TRACE_EXAMPLE.json`](PHASE8_TRACE_EXAMPLE.json). No live model calls or model training were performed.

Human-adjudicated ABSA aspect/sentiment accuracy, ticket/policy accuracy, answer-theme quality and support draft usefulness remain pending. Phase 8 is implemented and verified; developer acceptance is the remaining gate.


Phase 7 developer acceptance was granted on 2026-12-02, including the documented limitations. Validation evidence above is preserved. Classification accuracy, policy applicability accuracy and support draft usefulness are recorded for Phase 8 evaluation. No tests were rerun for acceptance bookkeeping.

## Phase 9 verification resumed — 2026-12-03

Docker listed the API, worker, Redis and PostgreSQL containers for disposable project `reviewiq-p9-e2e-20261203`. The Streamlit health endpoint on localhost:8501 returned `ok`. These checks establish environment availability only. Existing browser screenshots were preserved. The support edit section of the automated walkthrough expects specific opening and closing lines. No application defect or successful support edit was established by that inspection. The remaining interactive workflows and final walkthrough are pending.
Interactive verification stopped before sign-in. Both the in-app browser and Windows Computer Use returned native pipe unavailable (OS error 2). No browser test was rerun. This earlier status was superseded by developer-provided manual verification results on 2026-12-03, recorded in the Phase 9 final verification entry below.

### Phase 9 support validation diagnosis — 2026-12-03

For ticket ad5ee8c8-ffeb-480e-b439-aaeca88afad4, read-only SQL found revision 1 awaiting approval, 14 LF characters, zero CR characters, and exact membership of both citation excerpts. API logs confirm request de463357b6d34a0dba590285e46f126b returned 422. Historical request bodies are unavailable. Container support.py and ingestion_api.py SHA256 hashes match the workspace. The requested new opening is outside the existing allowed framing. The UI now lists allowed framing explicitly. The API error handler now exposes only the known unsupported_edit detail, with other details remaining sanitized, and the UI explains the edit constraint. No citation or revision validation changed.

Blank external ID remains unresolved. Current frontend converts blank or whitespace to null, sends an idempotency header, and current API accepts null. No payload from the failed attempt was recovered, so no speculative intake fix was made.

New focused test file test_phase9_support_validation.py passed 4 tests with one upstream AnyIO warning in 7.70 seconds. Scoped Ruff check passed. Tests cover null and newline JSON parsing, LF/CRLF exact passages, unsupported framing and altered citation rejection, and safe error propagation. These are automated checks, not manual browser acceptance. Initial test attempts failed before execution because local environments had missing Python/dependencies or incompatible binary packages. A separate .venv-phase9-fixes environment was created using uv sync --locked. Running API services were not updated or restarted. Manual verification of the UI guidance and rebuilt API error response remains pending.

## Phase 9 final fixes and verification — 2026-12-03

Developer reported completion of all seven frontend pages, the catalog, ingestion, enrichment, analytics, knowledge citations/abstention, full support edit/approve/reject/regenerate workflows, evaluation at 48 passed and zero failed, Operations, narrow viewport and keyboard navigation. These manual results were supplied by the developer; this pass did not repeat the walkthrough.

The intermittent approval `invalid_api_response` was an actual response contract mismatch: the approvals API returns `action_id`, while the frontend `DecisionDTO` incorrectly required an `id` field. Removed the incorrect field. A focused integration test validates the returned DTO, idempotent replay, a repeated unkeyed decision conflict, role denial, exactly one approval row and one approval audit event. Blank external ticket ID was tested once in the isolated Phase 9 integration database using the current Streamlit payload contract (`null` plus idempotency key). Creation returned 201; replay returned the same ticket; authorization remained enforced; one ticket persisted. The earlier failure is not reproducible with the current implementation.

The backend error handler preserves only the allowlisted `unsupported_edit` code for that known detail and keeps all other exception details sanitized. Focused error-code tests pass. Session tests already present cover expired local token cleanup and session isolation, and existing backend tests cover JWT expiry and API role enforcement. The documented API has no token revocation endpoint, so sign-out clears only the current Streamlit session and previously issued tokens remain valid until expiry.

The disposable demo database contained 10 enriched reviews and zero `review_search_index` rows. This was the cause of retrieval abstention. Ran the existing bounded worker command once, which indexed all 10 reviews. There is no API operation or UI action to queue review indexing. The demo guide now documents the operator command and current limit. The question grammar remains fixed; supported examples are now shown in the Customer Intelligence page and demo guide. SQL metrics remain query-catalog backed. Retrieval remains citation-backed with abstention.

Remaining Phase 9 API coverage gaps are documented rather than waived. Global `/api/v1/audit/events` browsing is absent, while per-ticket audit history works. The Evaluation UI has no deliberately failing fixture demonstration. Review indexing is available as a bounded worker CLI command and is not enqueued from the UI. These were named in the original Phase 9 prompt as requested views/workflows, so Phase 9 acceptance is HOLD pending developer decision on those criteria or authorized implementation. No replacement fixtures were generated.

Screenshot inventory: 30 new dated captures were visually inspected. Fourteen useful distinct captures were retained and renamed with descriptive filenames. Sixteen duplicates, partial captures, redundant views and stale error states were removed. The retained images contain demo account email addresses and synthetic records, with no passwords, tokens or real customer details observed. The screenshot index is `frontend/demo/screenshots/README.md`. Previously existing named screenshots were preserved.

Focused command `backend/.venv-phase9-fixes/Scripts/python.exe -m pytest tests/test_phase9_acceptance.py tests/test_phase9_support_validation.py tests/test_phase9_frontend_api_contract.py tests/test_phase2.py::test_signed_token_validation -q -p no:cacheprovider --basetemp=D:\\PROJECTS\\reviewiq\\.pytest_tmp_p9_acceptance` passed 9 tests with one upstream AnyIO deprecation warning. The approval/integration tests used isolated disposable PostgreSQL and Redis; demo volumes and records were not involved. Review indexing changed only the disposable demo's expected search-index rows. Strict UTF-8 validation of this report now passes after replacing the single stray Windows-1252 em dash at byte offset 68545 with its UTF-8 encoding. Scoped Ruff is being finalized; repository-wide formatting/lint/type checks remain required before acceptance.


## Phase 9 acceptance gap implementation ? 2026-12-03

Implemented the three remaining requested capabilities while preserving existing data and the frozen `core_regression_v1` fixture set:

- Added an administrator-only review-index enqueue endpoint and Products & reviews UI. The job uses the shared ingestion ledger/RQ worker, permits only 20 reviews per pass, rejects duplicate active submissions and reports the indexed count or a sanitized error code. Indexing continues to use the existing idempotent `index_reviews` function and retrieval/citation path.
- Added the read-only admin `/api/v1/audit/events` timeline with stable cursor pagination and action/resource/actor filters. It displays actor, action, timestamp, request and resource identity; only allowlisted scalar operational metadata is returned. The append-only database audit records are not modified.
- Added a separate `core_regression_v1_failure_demo` run using the fixed `failure_demo_v1.json` repository fixture. It follows the existing linked evaluation job/run worker path, stores one expected/observed mismatch with a safe diagnostic, and is clearly distinguished in the UI. `core_regression_v1` fixture files and hashes are unchanged.

Focused verification: `tests/test_phase9_acceptance_gaps.py` passed **3 tests** against a disposable database that was created and dropped by its fixture. The indexing check exercised authenticated enqueue, duplicate prevention, the bounded worker and persisted count, then submitted the supported battery complaint question through Customer Intelligence. Version-matched sentiment/aspect evidence enabled a deterministic test provider to return an excerpt validated against the indexed review citation ID; no model experiment was performed. The audit check verified admin-only access, filtering, actor/resource identity and redaction. The evaluation check verified the demonstration's persisted one-failed-check result and unchanged frozen-suite descriptor. One upstream Starlette/AnyIO deprecation warning remains. No complete browser walkthrough or frozen 48-case run was repeated.

Ruff repository lint passed (`ruff check backend/app ... frontend`); formatting check passed with 59 files already formatted. The new migration `0009_review_index_jobs` was applied to the existing disposable Phase 9 database. Only API and worker images were rebuilt/recreated; Compose named data volumes were preserved. `suite_descriptor()` succeeded in both containers and returned the previously recorded core dataset/config/model hashes. Existing records and demo credentials were left in place.

Mypy is **not verified clean** in this environment. The project's Python 3.12 virtual environment has NumPy stubs that mypy cannot parse with the configured Python 3.10 target. The Python 3.10 virtual environment is incomplete (missing locked application dependencies). Retrying with Python 3.12 as the target exposed existing errors in NLP modules and pre-existing `Settings()` call typing in worker paths; no unrelated NLP typing changes were made. A narrowed mypy check over the changed API/evaluation modules and `verify_compose.py` reported no issues using Python 3.12 target, skipped imported-module checking and disabled the existing Pydantic `Settings()` constructor call-arg error. This scoped result does not replace the required full mypy gate, which remains open.

Earlier Phase 9 evidence remains applicable for expired JWTs, per-browser session isolation, RBAC, sign-out behavior and the allowlisted `unsupported_edit` API error code. These checks were not repeated here. The user's earlier manual evidence covers original pages, evaluation results (48 passed/0 failed), keyboard use and narrow viewport.

The 14 existing screenshots were preserved. New browser captures for indexing status/cited review retrieval, global audit filters and the failure demonstration were **not captured**: the available Computer Use browser pipe returned `OS error 2` during initialization. Backend integration checks do not replace the required browser verification. Do not mark Phase 9 accepted until these new screens and workflows are manually verified and screenshots are captured, and the required mypy check is resolved in a supported locked environment.

### Phase 9 battery aspect diagnosis (2026-12-04)

For headphones-a and the UTC interval [2026-01-10, 2026-12-05), retrieval run e3266248-9618-4298-a686-382e87b7851b recorded zero hits with aspect battery. Review 96a93766-176c-422f-8ee2-a701fe011351 already had a search index entry. After its first enrichment, overall-bilstm-absa-1 result version 1 had two negative aspect keys, battery_life and charging_frequency. A read-only live replay of the candidate cohort and index join found zero candidates for battery and one for battery_life. For the unchanged question, production evidence preparation and Qwen generation/validation returned answered with the cited quote "battery drains within three hours". This replay exercised backend components directly. The focused Streamlit form regression passed (1 passed, 16 deselected).

### Phase 9 Operations audit filter regression (2026-12-04)

Streamlit AppTest with a mocked API verified explicit filter submission, previous/next pagination with the applied filter, and clearing the filter from page two to return to page one. The frontend pytest suite passed (18 tests). Ruff lint passed for frontend, and the Operations page and new test passed the Ruff format check.


## Final Phase 9 acceptance evidence (2026-12-04)

The developer confirmed the remaining manual checks on the existing demo. Indexing succeeded with one indexed review. Enrichment job `7b1ffa6a-e0a3-4977-8476-84a2300b2058` succeeded. For headphones-a, the battery question with the exact aspect `battery_life` returned the new review citation `review:96a93766-176c-422f-8ee2-a701fe011351`. The developer verified the global audit timeline after the Operations session-state fix. Earlier browser evidence covers the other demo steps, keyboard, narrow layout, session and role behavior.

The separate controlled demonstration completed successfully with one case, zero passed and one deliberately failed. Its diagnostic was “This fixed demonstration fixture intentionally disagrees with its expected outcome.” The original frozen suite retained 48 passed and zero failed. Both results are reused from the verified runs. The [screenshot index](../../frontend/demo/screenshots/README.md) covers 18 PNG files, including four final captures. Final inventory checks verified file signatures and index coverage.

### Final working-tree checks

- An isolated CPython 3.10.19 environment was created from the existing backend uv.lock using uv sync --locked. It selected mypy 1.16.1 and NumPy 2.2.6, matching the configured Python 3.10 target. The first full strict check identified one unused call-arg ignore at the review index worker's Settings() constructor. Removed the obsolete comment.
- The locked default backend pytest profile finished with 88 passed, 46 skipped and one upstream Starlette/AnyIO deprecation warning. The skips require disposable PostgreSQL/Redis or the Phase 3 validator. Prior 9-test acceptance/security and 3-test acceptance-gap integration runs remain the service-backed evidence. Frontend pytest passed all 18 tests.
- Closeout files: `backend/app/review_retrieval.py` (remove obsolete suppression), `backend/pyproject.toml` (pytest import path for the shared frontend DTO), `backend/tests/test_phase9_frontend_api_contract.py` (assert the implemented GET-only audit route), `frontend/tests/test_frontend.py` (Ruff formatting), `frontend/DEMO_GUIDE.md`, `frontend/demo/screenshots/README.md`, and the phase status and test reports. The existing Phase 9 implementation spans frontend entry point, pages, typed client, session, tests and demo assets, plus backend audit, support, indexing, evaluation, migration and packaging changes documented above.

Known limitations include exact persisted aspect keys for filtered review questions, bounded indexing of up to 20 reviews per pass, and client-session sign-out with JWT expiry enforced by FastAPI. The 48-case suite supplies deterministic regression evidence. Independent human-adjudicated model quality remains subject to the previously recorded Phase 8 limitations.

Final result: ACCEPT. The full configured command `uv run --locked mypy app verify_compose.py` passed all 38 source files. Locked backend Ruff lint and format passed (72 files formatted correctly). Frontend Ruff lint and format passed (21 files formatted correctly).

## Phase 10A local deployment verification (2026-12-05)

Based on Phase 9 commit 65bbab1. The test project reviewiq-p10a-check used dedicated volumes and loopback ports 18010/18510. Commands ran from the repository root with process-scoped RemoteSigned policy.

- setup.ps1 -Project reviewiq-p10a-check generated a private environment file and built the three application images. The API container reached the host Ollama tag inventory and found qwen3.5:2b and qwen2.5:3b. No inference was requested. Overriding the spaCy path to an absent directory made setup exit with its missing path and provisioning instructions.
- start.ps1 -Project reviewiq-p10a-check reached five healthy services. From the frontend container an HTTP request to the internal API readiness endpoint returned ok. alembic current returned 0009_review_index_jobs (head). The seed command created three synthetic accounts. An initial noninteractive Windows-piped seed/login probe returned HTTP 401 on login.
- A second start kept all five container IDs. After compose up -d --no-build --force-recreate --wait, the API signing secret matched its previous fingerprint. stop.ps1 followed by start.ps1 retained all three database users. Final stop.ps1 left zero running project services. Volumes were retained.
- Clean checkout verification used a local clone plus the proposed deployment files and separately provisioned model assets. Git checkout line endings differed from the frozen dataset inputs. The new path-specific .gitattributes produced byte-for-byte matches for all seven evaluation input/configuration and evidence files in a freshly materialized tree.

Untracked review: AGENTS.md contains local contributor instructions. backend/scripts/phase6_generation_diagnostic.py records raw provider responses from synthetic diagnostic fixtures; its companion backend/tests/test_phase6_diagnostic.py tests byte capture. Neither belongs in a runtime image. compose.local.yaml exposes a developer-only loopback database port and is outside the lifecycle Compose invocation. scripts/generate_gemini.py is a hosted-provider dataset generation tool with credential, external-data-transfer and cost implications. All five files were preserved outside the deployment changes.

Changed files: .env.phase1.example, .gitattributes, .gitignore, README.md, compose.yaml, frontend/.dockerignore, frontend/Dockerfile, scripts/compose-runtime.ps1, setup.ps1, start.ps1, stop.ps1, docs/development/LOCAL_STARTUP.md, docs/reports/TEST_REPORT.md and docs/reports/PHASE_STATUS.md.

Final clean-checkout retry: Docker Desktop was initially stopped. After docker desktop start, setup.ps1 -Demo -Project reviewiq-p10a-release built the application images, checked the two Ollama tags, migrated the independent database, reached five healthy services and reported http://127.0.0.1:18511. The interactive seed created three accounts. From the frontend container, POST /api/v1/auth/login with the freshly seeded admin credentials succeeded and GET /api/v1/auth/me returned admin using the issued bearer token. Both the API and worker suite_descriptor() dataset, configuration and model manifest hashes matched PHASE8_BASELINE.json. stop.ps1 -Project reviewiq-p10a-release stopped all services. The clone test used Git materialization of tracked files plus the proposed deployment changes, pre-staged assets and Docker build cache.

## P10B–D release verification · 2026-12-06

Two isolated restores preserved the database, checksummed uploads and vector search. The final supported, locked backend run passed **134/134** with two upstream warnings. Frontend passed **18/18** with one cache warning. Ruff passed lint and formatting across 93 files. Authenticated Chrome opened the new local Ollama review citation and rejected support revision. Trivy, pip-audit and detect-secrets were run. High/critical OS findings and residual model-runtime advisories keep the release on HOLD. The consolidated report records the earlier failed runs, fixes, exact checks, model traces, withheld gates and inventory. [Full release evidence](RELEASE_REVIEW.md)
