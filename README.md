# ReviewIQ

ReviewIQ provides a local FastAPI service with PostgreSQL and pgvector, Redis, and a separate RQ worker. The API exposes liveness and readiness endpoints and emits structured request logs with request and correlation IDs.

## Run locally

Use Docker with Compose and Linux containers. From the repository root on Windows CMD:

```cmd
copy .env.phase1.example .env.phase1
notepad .env.phase1
docker compose --env-file .env.phase1 -f compose.yaml up --build --wait --wait-timeout 150
```

Set a unique local PostgreSQL password in `.env.phase1` before starting. Keep that file private. The first build needs registry and package access.

- [Liveness](http://127.0.0.1:8000/health/live) checks whether the API can respond.
- [Readiness](http://127.0.0.1:8000/health/ready) checks PostgreSQL with pgvector and Redis. It returns HTTP 503 when either dependency is unavailable.
- [Interactive API docs](http://127.0.0.1:8000/docs) are generated from the running service.

From the repository root, run the worker smoke test and stop the stack when finished:

```cmd
docker compose --env-file .env.phase1 -f compose.yaml exec -T worker python -m app.worker smoke
docker compose --env-file .env.phase1 -f compose.yaml down
```

## Verified locally

The seven backend tests passed on Python 3.10, 3.11 and 3.12. All four Compose services became healthy, the worker completed its smoke job, and readiness recovered after PostgreSQL and Redis were stopped and restarted individually.
