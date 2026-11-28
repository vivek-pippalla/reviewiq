FROM python:3.11.15-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.10.6 /uv /usr/local/bin/uv
WORKDIR /srv/reviewiq
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project \
    && useradd --create-home --uid 10001 reviewiq \
    && mkdir -p /var/cache/reviewiq/huggingface /var/lib/reviewiq/uploads \
    && chown -R reviewiq:reviewiq /var/cache/reviewiq /var/lib/reviewiq \
    && chmod 700 /var/lib/reviewiq/uploads
COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations
ENV PATH="/srv/reviewiq/.venv/bin:$PATH"
USER reviewiq
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--log-config", "app/logging.json"]
