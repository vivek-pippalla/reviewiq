"""Phase 6 SQL and retrieval verification against disposable PostgreSQL."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session
from test_phase2 import live_config  # noqa: F401

from app.analytics import AnalyticsFilter, metrics
from app.db import make_engine
from app.models import Product, User
from app.review_retrieval import INDEX_VERSION, ReviewSearch, retrieve_reviews


@pytest.fixture
def cohort(live_config):  # noqa: F811
    engine = make_engine(live_config)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    command.upgrade(Config("alembic.ini"), "head")
    actor, p, other, job, run = [uuid4() for _ in range(5)]
    with Session(engine) as db:
        user = User(
            id=actor,
            email="p6@example.test",
            password_hash="unused",
            role="analyst",
            is_active=True,
        )
        db.add_all(
            [
                user,
                Product(id=p, external_product_id="p6-a", name="A"),
                Product(id=other, external_product_id="p6-b", name="B"),
            ]
        )
        db.flush()
        db.execute(
            text(
                "INSERT INTO ingestion_jobs(id,kind,source_system,requested_by,request_id) VALUES (:id,'documents','fixture',:actor,'p6')"
            ),
            dict(id=job, actor=actor),
        )
        db.execute(
            text(
                "INSERT INTO model_runs(id,run_granularity,task,request_id,model_name,pipeline_version,status) VALUES (:id,'batch','fixture','p6','fixture','p6-test','succeeded')"
            ),
            dict(id=run),
        )
        ids = []
        for index, label in enumerate(["negative", "negative", "positive", None]):
            identity = uuid4()
            ids.append(identity)
            db.execute(
                text("""INSERT INTO reviews(id,source_system,external_review_id,product_id,raw_text,rating,reviewed_at,ingestion_job_id,raw_hash,content_hash)
                VALUES (:id,'p6',:external,:product,'battery complaint',4,'2026-01-10',:job,:hash,:hash)"""),
                dict(
                    id=identity,
                    external=str(index),
                    product=p if index < 3 else other,
                    job=job,
                    hash="a" * 64,
                ),
            )
            if label:
                db.execute(
                    text("""INSERT INTO review_predictions(id,review_id,job_id,pipeline_version,result_version,bilstm_model_run_id,status,native_label,model_score,resolved_label,provenance)
                    VALUES (:id,:review,:job,'p6-test',1,:run,'succeeded',:label,0.5,:label,'{}')"""),
                    dict(id=uuid4(), review=identity, job=job, run=run, label=label),
                )
                db.execute(
                    text("""INSERT INTO review_aspects(id,review_id,model_run_id,pipeline_version,result_version,aspect_key,sentiment,category_key,mapping_version)
                    VALUES (:id,:review,:run,'p6-test',1,'battery',:label,'power','map-1')"""),
                    dict(id=uuid4(), review=identity, run=run, label=label),
                )
            vector = "[" + ",".join(["1"] + ["0"] * 383) + "]"
            db.execute(
                text(
                    "INSERT INTO review_search_index(review_id,content,embedding,embedding_model_version) VALUES (:id,'battery complaint',CAST(:v AS vector),:version)"
                ),
                dict(id=identity, v=vector, version=INDEX_VERSION),
            )
        db.commit()
        yield db, user, p, other, ids
    engine.dispose()


def query(**kwargs):
    return AnalyticsFilter(
        pipeline_version="p6-test",
        date_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        date_to=datetime(2026, 2, 1, tzinfo=timezone.utc),
        **kwargs,
    )


def test_hand_calculated_metrics_and_injection(cohort):
    db, user, p, other, ids = cohort
    result = metrics(db, user, "overview", query())
    rows = {r.metric_id: r for r in result.rows}
    assert rows["total_reviews"].value == 4
    assert rows["unknown_reviews"].value == 1
    assert rows["negative_percentage"].denominator == 3
    assert abs(rows["negative_percentage"].value - Decimal(200) / 3) < Decimal("0.000001")
    aspects = metrics(db, user, "aspects", query(category="power", mapping_version="map-1"))
    assert next(r for r in aspects.rows if r.metric_id == "total_reviews").value == 3
    assert metrics(db, user, "aspects", query(aspect="battery'; DROP TABLE reviews; --")).rows == ()
    assert metrics(db, user, "aspects", query(category="power", mapping_version="map-2")).rows == ()
    trends = metrics(db, user, "trends", query())
    assert next(r for r in trends.rows if r.metric_id == "total_reviews").value == 4
    compared = metrics(db, user, "compare", query(product_ids=(p, other)))
    assert {r.product_id: r.value for r in compared.rows if r.metric_id == "total_reviews"} == {
        p: 3,
        other: 1,
    }


@pytest.mark.parametrize("method", ["vector", "lexical", "union"])
def test_retrieval_scope_persistence_and_stability(cohort, monkeypatch, method):
    db, user, p, other, ids = cohort
    monkeypatch.setattr("app.review_retrieval.embed", lambda texts: [[1.0] + [0.0] * 383])
    data = ReviewSearch(**query(product_ids=(p,)).model_dump(), query="battery", method=method)
    first = retrieve_reviews(db, user, "p6", data)
    second = retrieve_reviews(db, user, "p6", data)
    assert first["hits"] == second["hits"]
    assert len(first["hits"]) == 3
    assert all(h["product_id"] == str(p) for h in first["hits"])
    persisted = db.execute(
        text("SELECT hits FROM retrieval_runs WHERE id=:id"), dict(id=first["retrieval_run_id"])
    ).scalar_one()
    assert persisted == first["hits"]


def test_empty_unknown_and_exclusive_time_window(cohort):
    db, user, p, other, ids = cohort
    unknown = metrics(db, user, "overview", query(product_ids=(other,)))
    assert (
        next(r for r in unknown.rows if r.metric_id == "negative_percentage").status
        == "unavailable"
    )
    f = query(product_ids=(p, other)).model_dump()
    f["date_from"] = datetime(2026, 2, 1, tzinfo=timezone.utc)
    f["date_to"] = datetime(2026, 3, 1, tzinfo=timezone.utc)
    empty = metrics(db, user, "compare", AnalyticsFilter(**f))
    totals = [r for r in empty.rows if r.metric_id == "total_reviews"]
    assert len(totals) == 2 and all(r.value == 0 and r.status == "empty" for r in totals)
    f = query().model_dump()
    f["date_to"] = datetime(2026, 1, 10, tzinfo=timezone.utc)
    boundary = metrics(db, user, "overview", AnalyticsFilter(**f))
    assert next(r for r in boundary.rows if r.metric_id == "total_reviews").value == 0


def test_mixed_answer_persists_required_prompt_lineage(cohort, monkeypatch):
    import hashlib
    from types import SimpleNamespace

    from app.intelligence import PROMPT, Question, ask

    db, user, product, other, ids = cohort
    monkeypatch.setattr("app.review_retrieval.embed", lambda texts: [[1.0] + [0.0] * 383])
    monkeypatch.setattr(
        "app.intelligence.explain",
        lambda question, aspect, evidence: dict(
            status="answered",
            answer="Battery complaints are present.",
            citations=[evidence[0]["hit"]],
        ),
    )
    result = ask(
        Question(
            **query(product_ids=(product,)).model_dump(),
            question="How many reviews and explain why",
        ),
        SimpleNamespace(state=SimpleNamespace(request_id="p6-lineage")),
        db,
        user,
    )
    assert result["status"] == "answered"
    stored = db.execute(
        text("SELECT prompt_hash,status FROM model_runs WHERE id=:id"),
        dict(id=result["model_run_id"]),
    ).one()
    assert stored == (hashlib.sha256(PROMPT.encode()).hexdigest(), "succeeded")
    assert (
        next(row.value for row in result["sql_metrics"].rows if row.metric_id == "total_reviews")
        == 3
    )
    hits = db.execute(
        text("SELECT hits FROM retrieval_runs WHERE id=:id"), dict(id=result["retrieval_run_id"])
    ).scalar_one()
    assert all(citation in hits for citation in result["citations"])
