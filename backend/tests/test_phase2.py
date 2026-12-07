import os
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from secrets import token_hex
from unittest.mock import patch
from uuid import uuid4

import jwt
import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from psycopg import sql
from redis import Redis
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.db import make_engine
from app.main import create_app
from app.models import AuditEvent, ModelRun, Product, User
from app.security import AUDIENCE, ISSUER, issue_token, token_subject
from app.seed import seed_users
from app.settings import Settings

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
PRODUCTS = "/api/v1/products"


def test_signed_token_validation() -> None:
    key, wrong_key, user = token_hex(32), token_hex(32), uuid4()
    token = issue_token(user, key, 60)
    assert token_subject(token, key) == user
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {
            "sub": str(user),
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now - timedelta(minutes=1),
            "nbf": now - timedelta(minutes=1),
            "exp": now - timedelta(seconds=1),
            "jti": str(uuid4()),
        },
        key,
        algorithm="HS256",
    )
    missing_claims = jwt.encode({"sub": str(user)}, key, algorithm="HS256")
    header, payload, signature = token.split(".")
    tampered = f"{header}.{payload}.{'A' if signature[0] != 'A' else 'B'}{signature[1:]}"
    for bad_token, secret in (
        (expired, key),
        (missing_claims, key),
        (tampered, key),
        (token, wrong_key),
        ("broken", key),
    ):
        with pytest.raises(HTTPException) as error:
            token_subject(bad_token, secret)
        assert error.value.status_code == 401


@pytest.fixture
def live_config(monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    pg_port = os.getenv("REVIEWIQ_TEST_POSTGRES_PORT")
    redis_port = os.getenv("REVIEWIQ_TEST_REDIS_PORT")
    password = os.getenv("REVIEWIQ_TEST_POSTGRES_PASSWORD")
    if not (pg_port and redis_port and password):
        pytest.skip("set REVIEWIQ_TEST_POSTGRES_PORT, REVIEWIQ_TEST_REDIS_PORT and test password")

    # The only database eligible for destructive migration tests is this new random database.
    name = f"reviewiq_test_{uuid4().hex}"
    with psycopg.connect(
        host="127.0.0.1",
        port=pg_port,
        user="reviewiq",
        password=password,
        dbname="postgres",
        autocommit=True,
    ) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            # Match the release container's init-vector.sql in each isolated database.
            with psycopg.connect(
                host="127.0.0.1", port=pg_port, user="reviewiq", password=password, dbname=name
            ) as fixture_db:
                fixture_db.execute("CREATE EXTENSION IF NOT EXISTS vector")
            for key, val in {
                "POSTGRES_HOST": "127.0.0.1",
                "POSTGRES_PORT": pg_port,
                "POSTGRES_USER": "reviewiq",
                "POSTGRES_PASSWORD": password,
                "POSTGRES_DB": name,
                "REDIS_HOST": "127.0.0.1",
                "REDIS_PORT": redis_port,
                "QUEUE_NAME": name,
                "JWT_SECRET": token_hex(32),
            }.items():
                monkeypatch.setenv(f"REVIEWIQ_{key}", val)
            yield Settings()
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def test_migration_seed_and_lineage(live_config: Settings) -> None:
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(cfg, "0001_core")
    engine = make_engine(live_config)
    try:
        schema = inspect(engine)
        assert set(schema.get_table_names()) == {
            "alembic_version",
            "users",
            "products",
            "audit_events",
            "model_runs",
        }
        assert next(c for c in schema.get_columns("model_runs") if c["name"] == "job_id")[
            "nullable"
        ]
        assert [fk["constrained_columns"] for fk in schema.get_foreign_keys("model_runs")] == [
            ["retry_of_model_run_id"]
        ]
        with Session(engine) as db:
            secrets = {role: token_hex(16) for role in ("admin", "analyst", "support")}
            assert seed_users(db, secrets) == 3
            saved = {user.role: user.password_hash for user in db.scalars(select(User))}
            assert seed_users(db, {role: token_hex(16) for role in secrets}) == 0
            assert {user.role: user.password_hash for user in db.scalars(select(User))} == saved
            assert all(value.startswith("$argon2id$") for value in saved.values())
            base = dict(task="absa", request_id="run-1", model_name="demo", pipeline_version="v1")
            batch = ModelRun(**base, run_granularity="batch", status="started", job_id=uuid4())
            db.add(batch)
            db.flush()
            call = ModelRun(
                **base,
                run_granularity="llm_call",
                status="failed",
                provider="local",
                prompt_version="p1",
                prompt_hash="a" * 64,
                retry_of_model_run_id=batch.id,
                error_code="timeout",
            )
            db.add(call)
            db.commit()
            assert call.input_tokens is None and call.output_tokens is None
            for invalid in (
                {"run_granularity": "llm_call", "status": "failed"},
                {"run_granularity": "batch", "status": "bogus"},
                {"run_granularity": "batch", "status": "failed", "input_tokens": -1},
            ):
                db.add(ModelRun(**base, **invalid))
                with pytest.raises(IntegrityError):
                    db.commit()
                db.rollback()
        command.downgrade(cfg, "base")
        assert set(inspect(engine).get_table_names()) == {"alembic_version"}
        command.upgrade(cfg, "0001_core")
        assert "model_runs" in inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_live_auth_catalog_and_audit(live_config: Settings) -> None:
    command.upgrade(Config(str(Path(__file__).resolve().parents[1] / "alembic.ini")), "0001_core")
    engine = make_engine(live_config)
    passwords = {role: token_hex(16) for role in ("admin", "analyst", "support")}
    host = f"audit-{uuid4().hex}"
    limit_key = "reviewiq:login:" + sha256(host.encode()).hexdigest()
    try:
        with Session(engine) as db:
            seed_users(db, passwords)
        with TestClient(create_app(live_config), client=(host, 1234)) as client:
            assert client.get(PRODUCTS).status_code == 401
            assert (
                client.post(
                    LOGIN, json={"email": "admin@demo.invalid", "password": "wrong"}
                ).status_code
                == 401
            )
            assert (
                client.post(
                    LOGIN, json={"email": "absent@demo.invalid", "password": "wrong"}
                ).status_code
                == 401
            )
            headers = {}
            for role, password in passwords.items():
                login = client.post(
                    LOGIN, json={"email": f"{role}@demo.invalid", "password": password}
                )
                assert login.status_code == 200
                assert login.headers["Cache-Control"] == "no-store"
                header = {"Authorization": f"Bearer {login.json()['access_token']}"}
                headers[role] = header
                assert client.get(ME, headers=header).json()["role"] == role
                assert client.get(PRODUCTS, headers=header).status_code == 200
                if role != "admin":
                    assert (
                        client.post(
                            PRODUCTS,
                            headers=header,
                            json={
                                "external_product_id": "demo",
                                "name": "Demo",
                            },
                        ).status_code
                        == 403
                    )
            assert client.get(ME, headers={"Authorization": "Bearer invalid"}).status_code == 401
            admin = headers["admin"]
            payload = {"external_product_id": "demo", "name": "Demo"}
            assert client.post(PRODUCTS, headers=admin, json={"name": " "}).status_code == 422
            created = client.post(
                PRODUCTS, headers={**admin, "X-Request-ID": "audit-phase2"}, json=payload
            )
            assert created.status_code == 201
            item = PRODUCTS + "/" + created.json()["id"]
            assert client.post(PRODUCTS, headers=admin, json=payload).status_code == 409
            assert (
                client.patch(item, headers=headers["support"], json={"name": "Bad"}).status_code
                == 403
            )
            assert (
                client.patch(item, headers=admin, json={"name": "Updated"}).json()["name"]
                == "Updated"
            )
            assert (
                client.patch(
                    item, headers=admin, json={"external_product_id": "changed"}
                ).status_code
                == 422
            )
            with patch("app.services.audit_product", side_effect=RuntimeError("sensitive detail")):
                failed = client.post(
                    PRODUCTS, headers=admin, json={**payload, "external_product_id": "rollback"}
                )
                assert failed.status_code == 500 and "sensitive detail" not in failed.text
            with Session(engine) as db:
                rows = list(db.scalars(select(AuditEvent).order_by(AuditEvent.occurred_at)))
                assert [r.event_type for r in rows] == ["product.created", "product.updated"]
                assert rows[0].request_id == "audit-phase2" and rows[0].actor_id is not None
                assert rows[1].metadata_json == {"changed_fields": ["name"]}
                assert (
                    db.scalar(select(Product).where(Product.external_product_id == "rollback"))
                    is None
                )
                with pytest.raises(DBAPIError, match="append-only"):
                    db.execute(text("DELETE FROM audit_events"))
                db.rollback()
                user = db.scalar(select(User).where(User.role == "admin"))
                assert user is not None
                user.role = "analyst"
                db.commit()
                assert client.post(PRODUCTS, headers=admin, json=payload).status_code == 403
                user.is_active = False
                db.commit()
                assert client.get(ME, headers=admin).status_code == 403
            with Redis(host="127.0.0.1", port=live_config.redis_port) as redis:
                assert 0 < redis.ttl(limit_key) <= 60
                redis.set(limit_key, 10, ex=60)
            assert (
                client.post(
                    LOGIN, json={"email": "admin@demo.invalid", "password": "wrong"}
                ).status_code
                == 429
            )
    finally:
        engine.dispose()
        with Redis(host="127.0.0.1", port=live_config.redis_port) as redis:
            redis.delete(limit_key)
