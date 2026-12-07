"""P4C integration with real PostgreSQL and mocked model calls (no inference)."""

import sys
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from test_phase2 import live_config  # noqa: F401 - reuse fixture, not completed tests

from app.db import make_engine
from app.enrichment import claim_enrichment, process_enrichment, request_enrichment
from app.ingestion_csv import CsvProblem
from app.ingestion_dispatch import reconcile
from app.ingestion_repo import one
from app.main import create_app
from app.models import Product, User
from app.security import issue_token
from app.sentiment import BiLSTMPrediction, BiLSTMPredictor

SOURCE = "The battery is great but battery charging is slow and I still enjoy using this phone every day."


@pytest.fixture
def context(live_config, monkeypatch):  # noqa: F811
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    import absa_component
    import summary_component

    def primary(self, source):
        spans = []
        for phrase, polarity in (
            ("battery is great", "positive"),
            ("battery charging is slow", "negative"),
        ):
            start = source.index(phrase)
            spans.append(
                dict(text=phrase, polarity=polarity, start_char=start, end_char=start + len(phrase))
            )
        result = absa_component.validate(
            {
                "aspects": [
                    dict(aspect="battery", mentions=["battery"], sentiment="mixed", evidence=spans)
                ]
            },
            source,
            self.config.model,
        )
        return result, "a" * 64, 30, 20

    monkeypatch.setattr(absa_component.Primary, "__call__", primary)
    monkeypatch.setattr(
        summary_component.Ollama,
        "__call__",
        lambda self, source: ("Great battery, slow charging.", "b" * 64, 25, 6),
    )
    monkeypatch.setattr(
        summary_component.Flan, "__call__", Mock(side_effect=AssertionError("FLAN disabled"))
    )
    monkeypatch.setattr(
        BiLSTMPredictor,
        "predict",
        lambda self, source: BiLSTMPrediction(
            status="succeeded",
            native_label="positive",
            model_score=0.8,
            model_artifact_hash="c" * 64,
            tokenizer_artifact_hash="d" * 64,
            latency_ms=1,
        ),
    )
    command.upgrade(Config("alembic.ini"), "head")
    engine = make_engine(live_config)
    actor, product, source_job = uuid4(), uuid4(), uuid4()
    with Session(engine) as db, db.begin():
        db.add(User(id=actor, email="p4c@example.test", password_hash="unused", role="admin"))
        db.add(Product(id=product, external_product_id="p4c", name="P4C"))
        db.flush()
        db.execute(
            text("""INSERT INTO ingestion_jobs(id,kind,source_system,requested_by,request_id,state)
            VALUES (:id,'documents','fixture',:actor,'fixture','succeeded')"""),
            dict(id=source_job, actor=actor),
        )

    def review(source=SOURCE):
        identity = uuid4()
        with Session(engine) as db, db.begin():
            db.execute(
                text("""INSERT INTO reviews(id,source_system,external_review_id,product_id,
                raw_text,rating,ingestion_job_id,raw_hash,content_hash,reviewed_at)
                VALUES (:id,'fixture',:external,:product,:source,4,:job,:hash,:hash,now())"""),
                dict(
                    id=identity,
                    external=str(identity),
                    product=product,
                    source=source,
                    job=source_job,
                    hash="f" * 64,
                ),
            )
        return identity

    def queue(identity, force=False, parent=None):
        with Session(engine) as db, db.begin():
            return dict(
                request_enrichment(db, identity, "review-nlp-v1", actor, "p4c-test", force, parent)
            )

    def work(job):
        token = uuid4()
        assert claim_enrichment(engine, job["id"], token)
        process_enrichment(engine, live_config, job["id"], token)
        with Session(engine) as db:
            return dict(one(db, "SELECT * FROM ingestion_jobs WHERE id=:id", id=job["id"]))

    try:
        yield live_config, engine, actor, review, queue, work
    finally:
        engine.dispose()


def test_versions_multispan_provenance_and_source_immutability(context):
    config, engine, actor, review, queue, work = context
    identity = review()
    job = queue(identity)
    with pytest.raises(CsvProblem, match="enrichment_active"):
        queue(identity)
    assert work(job)["state"] == "succeeded"
    assert not claim_enrichment(engine, job["id"], uuid4())
    assert queue(identity)["id"] == job["id"]
    second = queue(identity, force=True)
    assert second["result_version"] == 2
    assert work(second)["state"] == "succeeded"
    with Session(engine) as db:
        preds = (
            db.execute(text("SELECT * FROM review_predictions ORDER BY result_version"))
            .mappings()
            .all()
        )
        assert len(preds) == 2 and preds[0]["resolved_label"] == "mixed"
        assert preds[0]["native_label"] == "positive" and preds[0]["model_score"] == 0.8
        spans = (
            db.execute(text("SELECT * FROM review_aspect_evidence ORDER BY ordinal"))
            .mappings()
            .all()
        )
        assert len(spans) == 4
        assert all(SOURCE[s["span_start"] : s["span_end"]] == s["evidence_text"] for s in spans)
        runs = db.execute(text("SELECT * FROM model_runs")).mappings().all()
        assert len(runs) == 6 and all(r["pipeline_version"] == "review-nlp-v1" for r in runs)
        assert {r["provider"] for r in runs} == {"ollama", "tensorflow"}
        assert all(
            r["prompt_hash"] and r["input_tokens"] for r in runs if r["provider"] == "ollama"
        )
        assert (
            one(db, "SELECT raw_text FROM reviews WHERE id=:id", id=identity)["raw_text"] == SOURCE
        )
    for table in (
        "reviews",
        "review_predictions",
        "review_aspects",
        "review_aspect_evidence",
        "review_summaries",
    ):
        with Session(engine) as db, pytest.raises(DBAPIError, match="immutable"):
            db.execute(text(f"DELETE FROM {table}"))


def test_partial_retry_checkpoints_and_unavailable_summary(context, monkeypatch):
    import summary_component

    monkeypatch.setenv("REVIEWIQ_SUMMARY_FLAN_ENABLED", "false")
    config, engine, actor, review, queue, work = context
    calls = Mock(side_effect=OSError("private provider detail"))
    monkeypatch.setattr(summary_component.Ollama, "__call__", calls)
    identity = review()
    job = queue(identity)
    for attempt in range(3):
        result = work(job)
        assert result["state"] == ("retry_wait" if attempt < 2 else "partial")
        if attempt < 2:
            with Session(engine) as db, db.begin():
                db.execute(
                    text("UPDATE ingestion_jobs SET state='queued' WHERE id=:id"), {"id": job["id"]}
                )
    with Session(engine) as db:
        runs = db.execute(text("SELECT * FROM model_runs ORDER BY started_at")).mappings().all()
        assert len(runs) == 5
        summary = one(db, "SELECT * FROM review_summaries")
        assert summary["summary_text"] == SOURCE and summary["status"] == "unavailable"
        assert summary["model_run_id"] is None
        assert "private provider detail" not in str(summary)
        assert len([r for r in runs if r["retry_of_model_run_id"]]) == 2
    monkeypatch.setattr(
        summary_component.Ollama,
        "__call__",
        lambda self, source: ("Great battery.", "b" * 64, 12, 3),
    )
    retry = queue(identity, force=True, parent=job["id"])
    assert work(retry)["state"] == "succeeded"
    with Session(engine) as db:
        assert db.execute(text("SELECT count(*) FROM model_runs")).scalar() == 6
        assert db.execute(text("SELECT count(*) FROM review_summaries")).scalar() == 2


def test_flan_fallback_persists_model_identity_and_keeps_source_immutable(context, monkeypatch):
    import summary_component

    config, engine, actor, review, queue, work = context
    monkeypatch.setenv("REVIEWIQ_SUMMARY_FLAN_ENABLED", "true")
    monkeypatch.setattr(
        summary_component.Ollama, "__call__", Mock(side_effect=OSError("provider unavailable"))
    )
    revision = "e2556293d612b3b5fb3cc1f1d6037649b0416a3e"

    def summarize_with_flan(self, source):
        self.last_config = {
            "prefix": "summarize: ",
            "max_length": 200,
            "min_length": 30,
            "no_repeat_ngram_size": 3,
            "num_beams": 4,
            "early_stopping": True,
            "length_penalty": 2.0,
        }
        self.last_prompt_hash = "f" * 64
        return "Clear sound, fast battery drain.", revision, 18, 9

    monkeypatch.setattr(summary_component.Flan, "__call__", summarize_with_flan)
    identity = review()
    job = queue(identity)
    assert work(job)["state"] == "succeeded"

    with Session(engine) as db:
        source = one(db, "SELECT raw_text FROM reviews WHERE id=:id", id=identity)["raw_text"]
        saved = one(db, "SELECT * FROM review_summaries")
        run = one(db, "SELECT * FROM model_runs WHERE id=:id", id=saved["model_run_id"])
        assert source == SOURCE
        assert saved["summary_text"] == "Clear sound, fast battery drain."
        assert saved["status"] == "succeeded"
        assert run["provider"] == "transformers"
        assert run["model_name"] == "vivek-pippalla1427/reviewiq-flan-t5-small"
        assert run["model_version"] == revision
        assert run["prompt_version"] == "review-summary-flan-config-1"
        assert run["prompt_hash"] == "f" * 64
        assert run["metadata_json"]["generation"]["prefix"] == "summarize: "
        old_id = saved["id"]

    retry = queue(identity, force=True, parent=job["id"])
    assert work(retry)["state"] == "succeeded"
    with Session(engine) as db:
        summaries = (
            db.execute(text("SELECT * FROM review_summaries ORDER BY result_version"))
            .mappings()
            .all()
        )
        assert len(summaries) == 2 and summaries[0]["id"] == old_id
        assert (
            one(db, "SELECT raw_text FROM reviews WHERE id=:id", id=identity)["raw_text"] == SOURCE
        )


def test_short_summary_never_invokes_model(context, monkeypatch):
    import summary_component

    config, engine, actor, review, queue, work = context
    short = "battery is great but battery charging is slow"
    calls = Mock(side_effect=AssertionError("short review inference"))
    monkeypatch.setattr(summary_component.Ollama, "__call__", calls)
    assert work(queue(review(short)))["state"] == "succeeded"
    calls.assert_not_called()
    with Session(engine) as db:
        summary = one(db, "SELECT * FROM review_summaries")
        assert summary["status"] == "passthrough" and summary["model_run_id"] is None
        assert summary["summary_text"] == short
        assert (
            db.execute(text("SELECT count(*) FROM model_runs WHERE task='summary'")).scalar() == 0
        )


def test_api_reads_stored_results_and_authorization(context, monkeypatch):
    config, engine, actor, review, queue, work = context
    identity = review()
    headers = {
        "Authorization": "Bearer " + issue_token(actor, config.jwt_secret.get_secret_value(), 900)
    }
    with TestClient(create_app()) as client:
        url = f"/api/v1/reviews/{identity}/enrich"
        assert client.post(url, json={"pipeline_version": "review-nlp-v1"}).status_code == 401
        result = client.post(url, json={"pipeline_version": "review-nlp-v1"}, headers=headers)
        assert result.status_code == 202
        assert (
            client.post(
                url, json={"pipeline_version": "review-nlp-v1"}, headers=headers
            ).status_code
            == 409
        )
        work({"id": UUID(result.json()["job_id"])})
        monkeypatch.setattr(
            BiLSTMPredictor, "predict", Mock(side_effect=AssertionError("read inference"))
        )
        response = client.get(
            "/api/v1/reviews?pipeline_version=review-nlp-v1&sentiment=mixed", headers=headers
        )
        assert response.status_code == 200, response.text
        view = response.json()["items"][0]
        assert view["summary"]["summary_text"] == "Great battery, slow charging."
        assert len(view["aspects"][0]["evidence"]) == 2
        assert view["prediction"]["result_version"] == 1
        assert client.get("/api/v1/reviews?unexpected=true", headers=headers).status_code == 422
        assert (
            client.get(
                "/api/v1/reviews?date_from=2026-12-01T00:00:00Z&date_to=2026-01-01T00:00:00Z",
                headers=headers,
            ).status_code
            == 422
        )
        retry = client.post(
            f"/api/v1/jobs/{result.json()['job_id']}/retry",
            headers=headers,
            json={"mode": "reprocess", "pipeline_version": "review-nlp-v2"},
        )
        assert retry.status_code == 202


def test_dispatch_and_expired_lease_recovery(context):
    config, engine, actor, review, queue, work = context
    job = queue(review())
    rq = Mock()
    reconcile(engine, rq)
    rq.enqueue.assert_not_called()
    reconcile(engine, rq, include_nlp=True)
    assert rq.enqueue.call_args.args[0] == "app.enrichment.run_enrichment"
    assert rq.enqueue.call_args.kwargs["job_timeout"] == 900
    token = uuid4()
    assert claim_enrichment(engine, job["id"], token)
    assert not claim_enrichment(engine, job["id"], uuid4())
    with Session(engine) as db, db.begin():
        db.execute(
            text("UPDATE ingestion_jobs SET lease_until=now()-interval '1 second' WHERE id=:id"),
            {"id": job["id"]},
        )
    process_enrichment(
        engine, config, job["id"], token, execute=Mock(side_effect=AssertionError("stale lease"))
    )
    reconcile(engine, rq, include_nlp=True)
    with Session(engine) as db:
        assert (
            one(db, "SELECT * FROM ingestion_jobs WHERE id=:id", id=job["id"])["state"]
            == "retry_wait"
        )
        assert db.execute(text("SELECT count(*) FROM review_predictions")).scalar() == 0


def test_component_exception_does_not_block_other_components(context, monkeypatch):
    config, engine, actor, review, queue, work = context
    monkeypatch.setattr(
        BiLSTMPredictor, "predict", Mock(side_effect=RuntimeError("private failure"))
    )
    job = queue(review())
    with Session(engine) as db, db.begin():
        db.execute(
            text("UPDATE ingestion_jobs SET attempt=2,attempt_in_cycle=2 WHERE id=:id"),
            {"id": job["id"]},
        )
    assert work(job)["state"] == "partial"
    with Session(engine) as db:
        pred = one(db, "SELECT * FROM review_predictions")
        assert pred["status"] == "unavailable" and pred["native_label"] is None
        assert one(db, "SELECT * FROM review_summaries")["status"] == "succeeded"


def test_api_import_keeps_tensorflow_lazy():
    assert "tensorflow" not in sys.modules


def test_absa_fallback_keeps_actual_lineage(context, monkeypatch):
    import absa
    import absa_component
    from nlp_runtime import TraditionalABSA

    config, engine, actor, review, queue, work = context
    original = absa_component.Primary.__call__

    def fallback(self, source):
        from dataclasses import replace

        result = original(absa_component.Primary(summary_config()), source)[0]
        self.revision = "e" * 40
        return replace(result, model_id=absa.MODEL_ID)

    def summary_config():
        from summary_component import Config

        return Config()

    monkeypatch.setattr(absa_component.Primary, "__call__", Mock(side_effect=OSError("offline")))
    monkeypatch.setattr(TraditionalABSA, "__call__", fallback)
    assert work(queue(review()))["state"] == "succeeded"
    with Session(engine) as db:
        runs = (
            db.execute(text("SELECT * FROM model_runs WHERE task='absa' ORDER BY started_at"))
            .mappings()
            .all()
        )
        assert [(r["provider"], r["status"]) for r in runs] == [
            ("ollama", "failed"),
            ("transformers", "succeeded"),
        ]
        aspect = one(db, "SELECT * FROM review_aspects")
        assert aspect["model_run_id"] == runs[1]["id"]
        assert runs[1]["model_version"] == "e" * 40
        assert one(db, "SELECT * FROM review_summaries")["model_run_id"] not in [
            r["id"] for r in runs
        ]


def test_unusable_summary_and_worker_entry_point(context, monkeypatch):
    import summary_component

    from app.enrichment import run_enrichment

    config, engine, actor, review, queue, work = context
    monkeypatch.setenv("REVIEWIQ_NLP_ENABLED", "true")
    monkeypatch.setenv("REVIEWIQ_SUMMARY_FLAN_ENABLED", "false")
    monkeypatch.setattr(
        summary_component.Ollama, "__call__", lambda self, source: ("", "b" * 64, 12, 0)
    )
    job = queue(review())
    with Session(engine) as db, db.begin():
        db.execute(
            text("UPDATE ingestion_jobs SET attempt=2,attempt_in_cycle=2 WHERE id=:id"),
            {"id": job["id"]},
        )
    run_enrichment(str(job["id"]))
    run_enrichment(str(job["id"]))  # Duplicate RQ delivery cannot claim a finalized job.
    with Session(engine) as db:
        summary = one(db, "SELECT * FROM review_summaries")
        assert summary["status"] == "unavailable" and summary["summary_text"] == SOURCE
        assert summary["fallback_reason"] == "invalid_output"
        assert db.execute(text("SELECT count(*) FROM model_runs")).scalar() == 3
