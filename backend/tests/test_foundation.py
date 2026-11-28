import json
import logging
from unittest.mock import patch

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from redis.exceptions import ConnectionError

from app.main import create_app
from app.settings import Settings


@pytest.fixture
def config(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("REVIEWIQ_POSTGRES_PASSWORD", "test-secret-value")
    return Settings()


def test_configuration_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REVIEWIQ_POSTGRES_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="postgres_password"), TestClient(create_app()):
        pass
    monkeypatch.setenv("REVIEWIQ_POSTGRES_PASSWORD", "test-secret-value")
    monkeypatch.setenv("REVIEWIQ_REDIS_PORT", "70000")
    with pytest.raises(ValidationError) as exc:
        Settings()
    assert "70000" not in str(exc.value)
    assert "test-secret-value" not in str(exc.value)


def test_live_and_request_log(config: Settings, caplog: pytest.LogCaptureFixture) -> None:
    assert "test-secret-value" not in repr(config)
    with (
        TestClient(create_app(config)) as client,
        caplog.at_level(logging.INFO, logger="uvicorn.error"),
        patch("app.main.postgres_ready", side_effect=AssertionError),
        patch("app.main.redis_ready", side_effect=AssertionError),
    ):
        response = client.get(
            "/health/live?secret=test-secret-value",
            headers={"X-Request-ID": "req-7", "X-Correlation-ID": "flow-3"},
        )
        invalid = client.get("/health/live", headers={"X-Request-ID": "invalid id"})
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"] == "req-7"
    assert response.headers["X-Correlation-ID"] == "flow-3"
    assert len(invalid.headers["X-Request-ID"]) == 32
    assert invalid.headers["X-Correlation-ID"] == invalid.headers["X-Request-ID"]
    record = json.loads(caplog.records[0].getMessage())
    assert record["event"] == "http_request"
    assert record["request_id"] == "req-7"
    assert record["correlation_id"] == "flow-3"
    assert "test-secret-value" not in caplog.text


@pytest.mark.parametrize(
    ("postgres_ok", "redis_ok"), [(True, True), (False, True), (True, False), (False, False)]
)
def test_ready(config: Settings, postgres_ok: bool, redis_ok: bool) -> None:
    with (
        TestClient(create_app(config)) as client,
        patch("app.main.psycopg.connect") as connect,
        patch("app.main.queue_connection") as queue,
    ):
        connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = (
            True,
        )
        queue.return_value.__enter__.return_value.ping.return_value = True
        if not postgres_ok:
            connect.side_effect = psycopg.OperationalError("test-secret-value")
        if not redis_ok:
            queue.side_effect = ConnectionError("test-secret-value")

        response = client.get("/health/ready")
    assert response.status_code == (200 if postgres_ok and redis_ok else 503)
    assert response.json()["checks"] == {
        "postgres": "ok" if postgres_ok else "unavailable",
        "redis": "ok" if redis_ok else "unavailable",
    }
    assert "test-secret-value" not in response.text


def test_sanitized_error(config: Settings, caplog: pytest.LogCaptureFixture) -> None:
    app = create_app(config)

    @app.get("/broken")
    def broken() -> None:
        raise RuntimeError("test-secret-value")

    with TestClient(app) as client:
        result = client.get("/broken", headers={"X-Request-ID": "failure"})
        missing = client.get("/unknown")
    assert result.status_code == 500
    assert result.json() == {"code": "internal_error", "request_id": "failure"}
    assert missing.status_code == 404
    assert missing.json()["request_id"] == missing.headers["X-Request-ID"]
    assert "test-secret-value" not in caplog.text
