# ReviewIQ local operator guide

## First run

Use **Windows PowerShell 5.1**, Docker Desktop with its Linux engine, Docker Compose v2 supporting `up --wait`, and a local Ollama reachable from containers. Start Docker Desktop first. Host Python, Conda and uv are for development only. Have the approved assets available locally. Allow disk for the three images (reference image sizes 1.48 GB API, 3.43 GB worker, 868 MB frontend), two Ollama tags (4.61 GB combined), transformer caches, build cache, volumes and at least one full database/upload backup. Actual free-space needs depend on retained images and data.

1. Put the approved `best_model.keras` and `tokenizer.pkl` pair in the checkout root. Verify both against the hashes in `backend/app/settings.py`. Obtain them from the custodian. Treat pickle as executable input.
2. Locate the extracted `en_core_web_sm` 3.8.0 directory containing `config.cfg`. Provide a Hugging Face cache with intact snapshot/blob links for MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` and `yangheng/deberta-v3-base-absa-v1.1`. Approved manual provisioning uses `hf download sentence-transformers/all-MiniLM-L6-v2 --revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41` and `hf download yangheng/deberta-v3-base-absa-v1.1` with the intended `HF_HOME`. ReviewIQ loads locally. The release summary worker disables automatic FLAN fallback. [spaCy English model](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0)
3. Check `ollama list`. For a new installation with permission to acquire the models, provision `ollama pull qwen3.5:2b` and `ollama pull qwen2.5:3b`. Setup checks the two local tags. Docker must reach the local host endpoint `http://host.docker.internal:11434`.
4. From the root run `.\setup.ps1 -Demo`. On first run it creates `.env.reviewiq-local`. For custom locations set `REVIEWIQ_SPACY_PATH` and `REVIEWIQ_HF_CACHE` in that file and rerun. Setup generates separate random database and JWT secrets, builds images and privately prompts for three distinct demo passwords of 12–1024 characters. Existing accounts retain their hashes. Use the same Windows account for lifecycle scripts. Keep the checkout on a private local NTFS volume.
5. Open **http://127.0.0.1:8501**. Accounts are `admin@demo.invalid`, `analyst@demo.invalid` and `support@demo.invalid`. Populate products, synthetic documents and orders with the [demo guide](../../frontend/DEMO_GUIDE.md). Inspect **http://127.0.0.1:8000/docs** for the API.
6. Subsequent startup is `.\start.ps1`. Shutdown is `.\stop.ps1`. Stop preserves volumes. To run a second stack, use the same distinct lowercase `-Project reviewiq-example` on every command and assign unused `REVIEWIQ_API_PORT` and `REVIEWIQ_FRONTEND_PORT` in its generated file.

If Windows blocks a locally authored script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned -Force` in that PowerShell session. Machine policy takes precedence. From Command Prompt, a bare `.ps1` can open the associated editor. Use these commands instead.

```cmd
powershell -NoProfile -ExecutionPolicy RemoteSigned -File setup.ps1 -Demo
powershell -NoProfile -ExecutionPolicy RemoteSigned -File start.ps1
powershell -NoProfile -ExecutionPolicy RemoteSigned -File stop.ps1
```

## Backup, recovery and rollback

The recovery unit is a **drained, single-operator Compose project**. PostgreSQL owns application data, password hashes, embeddings, index definitions, job history, model traces and migrations. Uploaded CSV and knowledge file bytes live under UUID storage keys on the upload volume. Redis AOF survives normal restarts. A recovery onto a new project starts an empty Redis because all ledger jobs must already be terminal. Model caches and read-only host assets can be reprovisioned. Keep the application revision, container versions, model digests, asset locations and an encrypted copy of the environment file separately. A fresh target generates fresh signing and database secrets, invalidating existing browser tokens. Keep user-chosen login passwords separately.

Pause intake, stop the frontend and API, let the worker finish queued/running/retry jobs, then stop the worker. Use Operations before maintenance and check the ledger if the backup reports pending work. Close other DB clients. Keep PostgreSQL running. Exclude concurrent operators, CLI jobs and startup automation throughout the maintenance window.

```powershell
$stack = @('compose','--env-file','.env.reviewiq-local','-p','reviewiq-local','-f','compose.yaml')
docker @stack stop frontend api
# Let outstanding work finish before stopping the worker.
docker @stack stop worker
.\backup.ps1 -Project reviewiq-local -Destination D:\PrivateBackups\reviewiq-snapshot
.\start.ps1
```

Use a fresh directory on private, encrypted storage with enough free space. The logical archive contains a PostgreSQL custom dump, the Alembic head, an inventory of referenced file hashes, their original bytes and a completion checksum. The file inventory is cross-checked against database hashes. Configuration files, database login secrets, signing secrets, caches and Redis contents are excluded. Uploaded text, traces and password hashes remain sensitive. Protect the backup as application data. SHA-256 detects damage. Accept archives only from trusted operators. An incomplete directory lacks a valid completion manifest and must be set aside.

Restore into a **fresh named project**. The two target-name arguments must match. Existing persistent volumes cause refusal. The source can stay stopped or continue serving during verification. Use the same application revision, PostgreSQL 16 and compatible pgvector extension. Ensure the release database image is available. Never import arbitrary SQL dumps from an untrusted party.

```powershell
.\restore.ps1 -Project reviewiq-recovered -ConfirmProject reviewiq-recovered -Backup D:\PrivateBackups\reviewiq-snapshot
# Edit .env.reviewiq-recovered to use free ports and the approved model locations.
.\setup.ps1 -Project reviewiq-recovered
.\start.ps1 -Project reviewiq-recovered
```

Before switching users, verify the restored revision, row counts, file hashes, login, a known review, and a product-scoped document search. Confirm the vector path and citation contents. Restore compares the SQL inventory to the file manifest and verifies the resulting files. It uses one database transaction for pg_restore. A later file or startup failure leaves the target offline or incomplete. Quarantine it and retry under a new project name. To roll back a release, stop writes, switch back to the preserved prior project or restore its **pre-upgrade** snapshot with matching binaries, then revalidate. Writes since the recovery point require separate reconciliation. Individual historical Alembic downgrades can drop data. The supported operational rollback uses the snapshot.

## Security assumptions and troubleshooting

| Symptom or boundary | Operator action or control |
| --- | --- |
| Docker named pipe missing or readiness unavailable | Start Docker Desktop in Linux mode. Check `docker @stack ps`, `/health/live` and `/health/ready`. Check port conflicts and project selection. |
| Missing secrets, invalid JWT, unexpected login failure | Rerun setup to initialize or restrict the project file. Clear shell overrides. Confirm the project, stored credentials and active role. Changing the file alone cannot rotate an existing PostgreSQL role password. Sign out and sign in after recovery. |
| Cache, tag or generation unavailable | Verify the two local tags, mount paths, snapshot/blob links, and trusted hashes. Check sanitized model-run status and error code. Longer summaries pass the original text through when Qwen fails. Document questions can abstain and tickets can require manual handling. |
| Job stalls or upload fails | Inspect the job ID in Operations. Check worker health and file/migration compatibility. Use the existing retry action only for eligible jobs. CSVs have a 10 MiB and 10,000-row limit. PDF/DOCX/TXT processing has size and extraction bounds. Scans need a text source. |
| No answer or missing citation | Check product, dates, pipeline, persisted aspect key, indexed review status, document approval/effective dates and question grammar. Open the retrieved passage. Citation identity alone cannot establish semantic entailment. |
| Host or backup access | Use trusted local operators and synthetic data. Docker admins and the host can read volumes. Only API and frontend publish loopback ports. The bridge permits local provider access. No external LLM is needed. |
| Audit, uploads and authentication | Argon2 hashes, expiring HS256 tokens, resource checks, append-only audit records, generated storage keys and parameterized queries protect ordinary application paths. A DB administrator remains trusted. Logout clears browser-session credentials. Token expiry limits reuse. |
| Sharing diagnostics | Record request/job/model-run IDs, status and timing. Never share expanded Compose configuration, token-bearing traffic, raw private uploads, environment files or dumps. The release review lists scanner coverage and outstanding advisories. |

## Developer checks

Use uv 0.10.6 and Python 3.10–3.12 for the backend. The strict type configuration targets 3.10. From `backend/`, run `uv sync --locked --python 3.10`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, `uv run --locked mypy app verify_compose.py` and `uv run --locked python -m pytest -q -rs`. Use a new writable pytest basetemp. Service tests require an isolated PostgreSQL/pgvector and Redis project. Phase 3 also needs its specific disposable project, worker, host ports and synthetic JWT. Never point these tests at a demo database.

For frontend development use Python 3.11 with `frontend/requirements-dev.txt`, run `python -m pytest frontend/tests -q` from the root and use Ruff on `frontend`. The containerized user workflow above needs no development interpreter. [Release evidence and exact limitations](../reports/RELEASE_REVIEW.md)
