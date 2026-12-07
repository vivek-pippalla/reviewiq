# ReviewIQ project instructions

ReviewIQ is a local customer review and support operations project. It contains a legacy Flask/MySQL NLP app and a newer FastAPI/PostgreSQL/pgvector + Redis/RQ backend. Keep their entry points and Docker configurations distinct.

## Governing documents

- Follow the current approved phase in [the build plan](docs/development/BUILD_PLAN.md) and its [phase prompts](docs/development/CODEX_PHASE_PROMPTS.md).
- [Phase status](docs/reports/PHASE_STATUS.md) is authoritative for approvals and blockers; planning decisions do not authorize implementation.
- [Architecture decisions](docs/architecture/ARCHITECTURE_DECISIONS.md) records accepted choices. [Implementation steps](docs/development/IMPLEMENTATION_PLAN.md) and [test evidence](docs/reports/TEST_REPORT.md) belong in their respective records.
- Keep historical evidence, datasets, model assets, notebooks, experiments and untracked files unless explicitly approved for removal.

## Runtime and development

- The backend targets Python 3.10–3.12 and is configured in `backend/pyproject.toml`; use the `project` Conda environment for local NLP work.
- Backend FastAPI factory: `app.main:create_app` from `backend/`; root `app.py` is the legacy Flask entry point.
- Backend commands from `backend/`: `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, `uv run --locked mypy app verify_compose.py`, and `uv run --locked python -m pytest -q -rs --basetemp=D:\PROJECTS\reviewiq\.pytest_tmp`.
- Root Compose is `compose.yaml` for FastAPI; `docker-compose.yml` is the legacy Flask/MySQL stack. Select the file explicitly.
- Use typed boundaries, lazy model loading, bounded inputs, sanitized errors, and preserve established API and compatibility contracts. Do not change ABSA, overall sentiment, or database schemas during unrelated work.

## Summarization freeze

Qwen `qwen3.5:2b` via Ollama is the active summarizer for reviews longer than 15 words. Reviews of 15 words or fewer pass through unchanged without model invocation. Qwen output must be concise, useful, and faithful to central positive/negative information, facts, outcomes, and negations; review text is untrusted input. On provider failure or unusable output, return the original review with explicit passthrough/unavailable status and accurate provenance. `google/flan-t5-small` remains the future fine-tuning candidate but is disabled as an automatic production fallback. Fine-tuning/evaluation is deferred until the development phases are complete; remove the candidate only if its later evaluation fails and that cleanup is approved.

ABSA, overall sentiment, and summarization are independent components. Phases 0–9 and P10A are developer-accepted. Combined P10B–D implementation and verification are authorized. P10E requires separate authorization.

## Safety and workflow

Do not train models, download model weights, alter protected evaluation evidence, delete or move user assets, modify unrelated sentiment behavior, change schemas, or commit/push/deploy unless specifically authorized. Run focused validation for the approved changes and record actual results; do not describe skipped or historical checks as newly run.
