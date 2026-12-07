FROM python:3.11.18-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1 AS backend-runtime
COPY --from=ghcr.io/astral-sh/uv:0.10.6 /uv /usr/local/bin/uv
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/reviewiq/backend
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project \
    && useradd --create-home --uid 10001 reviewiq \
    && mkdir -p /var/cache/reviewiq/huggingface /var/lib/reviewiq/uploads \
    && chown -R reviewiq:reviewiq /var/cache/reviewiq /var/lib/reviewiq \
    && chmod 700 /var/lib/reviewiq/uploads
ENV PATH="/srv/reviewiq/backend/.venv/bin:$PATH"
COPY backend/scripts/phase6_benchmark_fixture.json ./scripts/phase6_benchmark_fixture.json
COPY docs/reports/PHASE6_RETRIEVAL_BENCHMARK.json /srv/reviewiq/docs/reports/PHASE6_RETRIEVAL_BENCHMARK.json

FROM backend-runtime AS nlp-dependencies
COPY backend/requirements-nlp.txt ./
# Constrain every existing backend dependency to the tested lock during resolution.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv export --locked --no-dev --no-hashes --format requirements-txt > /tmp/backend-constraints.txt \
    && uv pip install --index-strategy unsafe-best-match --python .venv/bin/python -c /tmp/backend-constraints.txt -r requirements-nlp.txt \
    && uv pip check --python .venv/bin/python

FROM backend-runtime AS api-embeddings
RUN --mount=type=cache,target=/root/.cache/uv \
    uv export --locked --no-dev --no-hashes --format requirements-txt > /tmp/backend-constraints.txt \
    && uv pip install --index-strategy unsafe-best-match --python .venv/bin/python \
      --extra-index-url https://download.pytorch.org/whl/cpu -c /tmp/backend-constraints.txt \
      torch==2.13.0+cpu transformers==5.10.1 \
    && uv pip check --python .venv/bin/python

FROM api-embeddings AS api
COPY backend/app ./app
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
USER reviewiq
RUN python -c "from app.evaluation import suite_descriptor; print(suite_descriptor())"
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--log-config", "app/logging.json"]

FROM nlp-dependencies AS nlp-worker
COPY backend/app ./app
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
USER reviewiq
RUN python -c "from app.evaluation import suite_descriptor; print(suite_descriptor())"
CMD ["python", "-m", "app.worker", "run"]
