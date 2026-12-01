FROM python:3.11.15-slim-bookworm AS backend-runtime
COPY --from=ghcr.io/astral-sh/uv:0.10.6 /uv /usr/local/bin/uv
WORKDIR /srv/reviewiq
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project \
    && useradd --create-home --uid 10001 reviewiq \
    && mkdir -p /var/cache/reviewiq/huggingface /var/lib/reviewiq/uploads \
    && chown -R reviewiq:reviewiq /var/cache/reviewiq /var/lib/reviewiq \
    && chmod 700 /var/lib/reviewiq/uploads
ENV PATH="/srv/reviewiq/.venv/bin:$PATH"

FROM backend-runtime AS nlp-dependencies
COPY requirements-nlp.txt ./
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
      torch==2.9.1+cpu transformers==4.57.3 \
    && uv pip check --python .venv/bin/python

FROM api-embeddings AS api
COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations
USER reviewiq
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--log-config", "app/logging.json"]

FROM nlp-dependencies AS nlp-worker
COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations
USER reviewiq
CMD ["python", "-m", "app.worker", "run"]
