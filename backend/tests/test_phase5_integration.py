"""P5 only: real PostgreSQL, existing API/jobs and deterministic model fixtures."""

import json
from io import BytesIO
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session
from test_phase2 import live_config  # noqa: F401

from app.db import make_engine
from app.document_chunks import DocumentChunk
from app.document_work import run_document
from app.main import create_app
from app.models import Product, User
from app.security import issue_token


@pytest.fixture
def context(live_config, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setenv("REVIEWIQ_UPLOAD_DIR", str(tmp_path))
    engine = make_engine(live_config)
    with engine.begin() as db:
        db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    command.upgrade(Config("alembic.ini"), "head")
    actor, reader, product, other = uuid4(), uuid4(), uuid4(), uuid4()
    with Session(engine) as db, db.begin():
        db.add_all(
            [
                User(id=actor, email="p5-admin@example.test", password_hash="unused", role="admin"),
                User(
                    id=reader,
                    email="p5-reader@example.test",
                    password_hash="unused",
                    role="analyst",
                ),
                Product(id=product, external_product_id="p5", name="Headphones"),
                Product(id=other, external_product_id="other", name="Other"),
            ]
        )
    vector = [1.0] + [0.0] * 383
    monkeypatch.setattr("app.document_api.dispatch", lambda *args: None)
    monkeypatch.setattr("app.document_work.embed", lambda texts: [vector for _ in texts])
    monkeypatch.setattr("app.knowledge.embed", lambda texts: [vector for _ in texts])
    monkeypatch.setattr(
        "app.document_work.chunk_document",
        lambda doc, version, filename, pages: [
            DocumentChunk(uuid4(), doc, version, filename, page, index, value, 0, len(value), 20)
            for index, (page, value) in enumerate(pages)
        ],
    )
    key = live_config.jwt_secret.get_secret_value()
    with TestClient(create_app()) as client:
        yield (
            client,
            engine,
            product,
            other,
            {"Authorization": "Bearer " + issue_token(actor, key, 900)},
            {"Authorization": "Bearer " + issue_token(reader, key, 900)},
        )
    engine.dispose()


def test_document_flow_scope_provenance_and_retry(context, monkeypatch):
    client, engine, product, other, admin, reader = context
    source = b"Battery troubleshooting: charge the headphones for two hours."

    def upload(value=source):
        response = client.post(
            "/api/v1/documents",
            headers=admin,
            data=dict(
                logical_document_key="battery-manual", category="manual", product_id=str(product)
            ),
            files=dict(file=("manual.txt", value, "text/plain")),
        )
        assert response.status_code == 202, response.text
        return response.json()

    first = upload()
    run_document(first["job_id"])
    query = dict(query="battery troubleshooting", product_id=str(product))
    assert client.post("/api/v1/retrieval/search", headers=reader, json=query).json()["hits"] == []
    assert (
        client.post(
            f"/api/v1/documents/{first['id']}/approve", headers=reader, json=dict(approved=True)
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/documents/{first['id']}/approve", headers=admin, json=dict(approved=True)
        ).status_code
        == 200
    )
    hits = client.post("/api/v1/retrieval/search", headers=reader, json=query).json()["hits"]
    assert len(hits) == 1 and hits[0]["retrieval_paths"] == ["vector", "lexical"]
    assert (
        client.post(
            "/api/v1/retrieval/search",
            headers=reader,
            json=dict(query="battery", product_id=str(other)),
        ).json()["hits"]
        == []
    )
    assert upload()["id"] == first["id"]
    run_document(first["job_id"])
    with engine.connect() as db:
        assert db.execute(text("SELECT count(*) FROM document_chunks")).scalar() == 1
        assert db.execute(text("SELECT count(*) FROM model_runs")).scalar() == 1
        assert (
            db.execute(
                text("SELECT state FROM ingestion_jobs WHERE id=:id"),
                dict(id=UUID(first["job_id"])),
            ).scalar()
            == "succeeded"
        )
        assert db.execute(text("SELECT count(*) FROM retrieval_runs")).scalar() == 3
    provider = Mock(
        return_value=BytesIO(
            json.dumps(
                dict(
                    message=dict(
                        content=json.dumps(
                            dict(
                                status="answered",
                                answer="Charge the headphones for two hours.",
                                citations=[hits[0]["citation_id"]],
                            )
                        )
                    ),
                    prompt_eval_count=40,
                    eval_count=12,
                )
            ).encode()
        )
    )
    monkeypatch.setattr("app.knowledge.urlopen", provider)
    answer = client.post(
        "/api/v1/knowledge/ask",
        headers=reader,
        json=dict(question="How do I charge?", product_id=str(product)),
    )
    assert answer.status_code == 200, answer.text
    assert answer.json()["citations"][0]["excerpt"] == source.decode()
    monkeypatch.setattr("app.knowledge.urlopen", Mock(side_effect=TimeoutError))
    assert (
        client.post(
            "/api/v1/knowledge/ask",
            headers=reader,
            json=dict(question="battery", product_id=str(product)),
        ).status_code
        == 424
    )
    with engine.connect() as db:
        assert set(
            db.execute(
                text("SELECT status FROM model_runs WHERE run_granularity='llm_call'")
            ).scalars()
        ) == {"succeeded", "timeout"}
    second = upload(b"New battery manual: charge for three hours.")
    run_document(second["job_id"])
    assert client.post("/api/v1/retrieval/search", headers=reader, json=query).json()["hits"] == []
    with engine.connect() as db:
        assert db.execute(text("SELECT count(*) FROM document_chunks")).scalar() == 2
        assert (
            db.execute(
                text("SELECT content FROM document_chunks WHERE document_id=:id"),
                dict(id=UUID(first["id"])),
            ).scalar()
            == source.decode()
        )


def test_failed_job_retry_and_index_definitions(context):
    client, engine, product, other, admin, reader = context
    response = client.post(
        "/api/v1/documents",
        headers=admin,
        data=dict(logical_document_key="broken", category="manual", product_id=str(product)),
        files=dict(file=("broken.pdf", b"%PDF-invalid", "application/pdf")),
    )
    assert response.status_code == 202
    job = response.json()
    run_document(job["job_id"])
    assert client.get(f"/api/v1/jobs/{job['job_id']}", headers=admin).json()["state"] == "failed"
    assert (
        client.post(
            f"/api/v1/jobs/{job['job_id']}/retry", headers=admin, json=dict(mode="failed_only")
        ).status_code
        == 202
    )
    with engine.connect() as db:
        indexes = set(
            db.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename='document_chunks'")
            ).scalars()
        )
        assert {"ix_document_chunks_fts", "ix_document_chunks_vector"} <= indexes


def test_expired_future_and_revoked_sources_are_excluded(context):
    client, engine, product, other, admin, reader = context
    response = client.post(
        "/api/v1/documents",
        headers=admin,
        data=dict(logical_document_key="timed", category="policy", product_id=str(product)),
        files=dict(file=("policy.txt", b"Battery troubleshooting policy.", "text/plain")),
    )
    doc = response.json()
    run_document(doc["job_id"])
    client.post(f"/api/v1/documents/{doc['id']}/approve", headers=admin, json=dict(approved=True))
    for update in [
        "effective_at=now()+interval '1 day'",
        "effective_at=NULL,expires_at=now()-interval '1 day'",
        "expires_at=NULL,is_approved=false",
    ]:
        with engine.begin() as db:
            db.execute(
                text("UPDATE documents SET " + update + " WHERE id=:id"), dict(id=UUID(doc["id"]))
            )
        result = client.post(
            "/api/v1/retrieval/search",
            headers=reader,
            json=dict(query="battery", product_id=str(product)),
        )
        assert result.status_code == 200
        assert result.json()["hits"] == []
    answer = client.post(
        "/api/v1/knowledge/ask",
        headers=reader,
        json=dict(question="battery", product_id=str(product)),
    )
    assert answer.json()["status"] == "insufficient_evidence"
    assert answer.json()["model_run_id"] is None
