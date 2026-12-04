import json
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from time import perf_counter
from typing import Literal
from uuid import uuid4

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from redis import Redis
from redis.exceptions import RedisError
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.analytics import router as analytics_router
from app.audit_api import router as audit_router
from app.db import make_engine
from app.document_api import router as document_router
from app.enrichment_api import router as enrichment_router
from app.evaluation_api import monitoring_router
from app.evaluation_api import router as evaluation_router
from app.ingestion_api import router as ingestion_router
from app.ingestion_csv import MAX_BYTES, CsvProblem
from app.intelligence import router as intelligence_router
from app.knowledge import router as knowledge_router
from app.review_retrieval import router as review_retrieval_router
from app.routes import router
from app.sentiment import OverallSentimentService
from app.settings import QueueSettings, Settings
from app.support import router as support_router

logger = logging.getLogger("uvicorn.error")
ID_PATTERN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}")


class UploadBodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"].rstrip("/") not in {
            "/api/v1/ingestions/reviews",
            "/api/v1/ingestions/tickets",
            "/api/v1/documents",
        }:
            await self.app(scope, receive, send)
            return
        seen = 0

        async def bounded_receive() -> Message:
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_BYTES + 65_536:
                raise HTTPException(413)
            return message

        await self.app(scope, bounded_receive, send)


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    checks: dict[str, Literal["ok", "unavailable"]] | None = None


class Error(BaseModel):
    code: str
    request_id: str


def queue_connection(settings: QueueSettings) -> Redis:
    return Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        socket_connect_timeout=settings.check_timeout_seconds,
        socket_timeout=settings.check_timeout_seconds,
    )


def postgres_ready(settings: Settings) -> bool:
    timeout = settings.check_timeout_seconds
    try:
        with psycopg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            user=settings.postgres_user,
            dbname=settings.postgres_db,
            password=settings.postgres_password.get_secret_value(),
            connect_timeout=timeout,
            options=f"-c statement_timeout={timeout * 1000}",
        ) as conn:
            row = conn.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
            ).fetchone()
            return row is not None and row[0] is True
    except (psycopg.Error, OSError):
        return False


def redis_ready(settings: QueueSettings) -> bool:
    try:
        with queue_connection(settings) as client:
            return client.ping() is True
    except (RedisError, OSError):
        return False


def safe_id(value: str | None, fallback: str) -> str:
    return value if value is not None and ID_PATTERN.fullmatch(value) else fallback


def error_response(request: Request, status: int, code: str) -> JSONResponse:
    error = Error(code=code, request_id=request.state.request_id)
    return JSONResponse(status_code=status, content=error.model_dump())


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            app.state.settings = settings if settings is not None else Settings()
        except ValidationError as exc:
            fields = sorted({str(error["loc"][0]) for error in exc.errors() if error["loc"]})
            raise RuntimeError(f"Invalid ReviewIQ configuration: {', '.join(fields)}") from None
        engine = make_engine(app.state.settings)
        app.state.engine = engine
        app.state.sentiment_service = OverallSentimentService.from_settings(app.state.settings)
        try:
            with queue_connection(app.state.settings) as redis:
                app.state.login_redis = redis
                yield
        finally:
            engine.dispose()

    app = FastAPI(title="ReviewIQ", version="0.1.0", lifespan=lifespan)
    app.add_middleware(UploadBodyLimit)
    app.include_router(router)
    app.include_router(ingestion_router)
    app.include_router(support_router)
    app.include_router(enrichment_router)
    app.include_router(document_router)
    app.include_router(knowledge_router)
    app.include_router(analytics_router)
    app.include_router(audit_router)
    app.include_router(review_retrieval_router)
    app.include_router(intelligence_router)
    app.include_router(evaluation_router)
    app.include_router(monitoring_router)

    @app.exception_handler(CsvProblem)
    async def ingestion_error(request: Request, exc: CsvProblem) -> JSONResponse:
        return error_response(request, exc.status, exc.code)

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        start = perf_counter()
        request_id = safe_id(request.headers.get("X-Request-ID"), uuid4().hex)
        correlation_id = safe_id(request.headers.get("X-Correlation-ID"), request_id)
        request.state.request_id = request_id
        try:
            response = await call_next(request)
        except Exception:
            response = error_response(request, 500, "internal_error")
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Correlation-ID"] = correlation_id
        logger.info(
            "%s",
            json.dumps(
                {
                    "event": "http_request",
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "service": "api",
                    "request_id": request_id,
                    "correlation_id": correlation_id,
                    "status": response.status_code,
                    "duration_ms": round((perf_counter() - start) * 1000, 2),
                }
            ),
        )
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        code = "unsupported_edit" if exc.detail == "unsupported_edit" else f"http_{exc.status_code}"
        response = error_response(request, exc.status_code, code)
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(request, 422, "invalid_request")

    @app.get("/health/live", response_model_exclude_none=True)
    def live() -> Health:
        return Health(status="ok")

    @app.get("/health/ready", responses={503: {"model": Health}})
    def ready(request: Request, response: Response) -> Health:
        config: Settings = request.app.state.settings
        checks: dict[str, Literal["ok", "unavailable"]] = {
            "postgres": "ok" if postgres_ready(config) else "unavailable",
            "redis": "ok" if redis_ready(config) else "unavailable",
        }
        if "unavailable" in checks.values():
            response.status_code = 503
            return Health(status="unavailable", checks=checks)
        return Health(status="ok", checks=checks)

    return app
