"""Focused integration checks for the Phase 9 acceptance gaps."""

import hashlib
import json
from uuid import uuid4

from sqlalchemy import text
from test_phase2 import live_config  # noqa: F401
from test_phase5_integration import context  # noqa: F401

from app import evaluation
from app.evaluation_work import run_evaluation
from app.knowledge import validate_answer
from app.review_retrieval import INDEX_VERSION, run_index_job


def _add_review(engine, product, actor):
    job_id, review_id = uuid4(), uuid4()
    bilstm_run, absa_run, aspect_id = uuid4(), uuid4(), uuid4()
    pipeline = "phase9-test"
    digest = hashlib.sha256(str(review_id).encode()).hexdigest()
    with engine.begin() as db:
        db.execute(
            text("""INSERT INTO ingestion_jobs
          (id,kind,source_system,file_hash,storage_key,requested_by,request_id,
           input_count,accepted_count,rejected_count,duplicate_count,conflict_count,state)
          VALUES (:id,'reviews_csv','phase9-test',:hash,:key,:actor,'phase9-test',1,1,0,0,0,'succeeded')"""),
            {"id": job_id, "hash": digest, "key": digest, "actor": actor},
        )
        db.execute(
            text("""INSERT INTO reviews
          (id,source_system,external_review_id,product_id,raw_text,rating,reviewed_at,
           ingestion_job_id,raw_hash,content_hash)
          VALUES (:id,'phase9-test',:external,:product,:content,2,now(),:job,:hash,:hash)"""),
            {
                "id": review_id,
                "external": str(review_id),
                "product": product,
                "content": "Battery problems are mentioned because the charge drains too quickly.",
                "job": job_id,
                "hash": digest,
            },
        )
        for model_run, task in (
            (bilstm_run, "overall_sentiment"),
            (absa_run, "aspect_sentiment"),
        ):
            db.execute(
                text("""INSERT INTO model_runs
                  (id,run_granularity,task,request_id,job_id,model_name,pipeline_version,status)
                  VALUES (:id,'batch',:task,'phase9-test',:job,:model,:pipeline,'succeeded')"""),
                {"id": model_run, "task": task, "job": job_id, "model": task, "pipeline": pipeline},
            )
        db.execute(
            text("""INSERT INTO review_predictions
              (id,review_id,job_id,pipeline_version,result_version,bilstm_model_run_id,absa_model_run_id,
               status,native_label,model_score,resolved_label,provenance)
              VALUES (:id,:review,:job,:pipeline,1,:bilstm,:absa,'succeeded','negative',0.9,'negative','{}'::jsonb)"""),
            {
                "id": uuid4(),
                "review": review_id,
                "job": job_id,
                "pipeline": pipeline,
                "bilstm": bilstm_run,
                "absa": absa_run,
            },
        )
        db.execute(
            text("""INSERT INTO review_aspects
              (id,review_id,model_run_id,pipeline_version,result_version,aspect_key,sentiment)
              VALUES (:id,:review,:model,:pipeline,1,'battery','negative')"""),
            {"id": aspect_id, "review": review_id, "model": absa_run, "pipeline": pipeline},
        )
        db.execute(
            text("""INSERT INTO review_aspect_evidence
              (id,review_aspect_id,ordinal,raw_mention,evidence_text,polarity,model_run_id)
              VALUES (:id,:aspect,0,'charge drains',:quote,'negative',:model)"""),
            {
                "id": uuid4(),
                "aspect": aspect_id,
                "quote": "Battery problems are mentioned because the charge drains too quickly.",
                "model": absa_run,
            },
        )
    return review_id


def test_review_index_job_is_bounded_deduplicated_and_citable(context, monkeypatch):  # noqa: F811
    client, engine, product, _, admin, reader = context
    actor = (
        engine.connect()
        .execute(text("SELECT id FROM users WHERE email='p5-admin@example.test'"))
        .scalar_one()
    )
    review_id = _add_review(engine, product, actor)
    monkeypatch.setattr("app.ingestion_dispatch.reconcile", lambda *args, **kwargs: None)
    vector = [1.0] + [0.0] * 383
    monkeypatch.setattr("app.review_retrieval.embed", lambda texts: [vector for _ in texts])
    assert client.post("/api/v1/reviews/index", headers=reader, json={}).status_code == 403

    def explain(question, aspect, evidence):
        answer = validate_answer(
            {
                "status": "answered",
                "answer": evidence[0]["quote"],
                "citations": [evidence[0]["hit"]["citation_id"]],
            },
            [item["hit"] for item in evidence],
        )
        return answer | {"_provider_tokens": (None, None), "_model_version": "test-provider"}

    monkeypatch.setattr("app.intelligence.explain", explain)
    accepted = client.post("/api/v1/reviews/index", headers=admin, json={})
    assert accepted.status_code == 202, accepted.text
    assert accepted.json()["batch_limit"] == 20
    assert client.post("/api/v1/reviews/index", headers=admin, json={}).status_code == 409
    run_index_job(accepted.json()["job_id"])
    job = client.get(f"/api/v1/jobs/{accepted.json()['job_id']}", headers=admin)
    assert job.status_code == 200 and job.json()["state"] == "succeeded"
    assert job.json()["result_count"] == 1
    with engine.connect() as db:
        assert (
            db.scalar(
                text("SELECT embedding_model_version FROM review_search_index WHERE review_id=:id"),
                {"id": review_id},
            )
            == INDEX_VERSION
        )
    result = client.post(
        "/api/v1/intelligence/ask",
        headers=admin,
        json={
            "pipeline_version": "phase9-test",
            "date_from": "2026-01-01T00:00:00Z",
            "date_to": "2027-01-01T00:00:00Z",
            "question": "Why do customers mention battery problems?",
            "aspect": "battery",
        },
    )
    assert result.status_code == 200, result.text
    intelligence = result.json()
    assert intelligence["status"] == "answered"
    assert (
        intelligence["qualitative_text"]
        == "Battery problems are mentioned because the charge drains too quickly."
    )
    assert [citation["citation_id"] for citation in intelligence["citations"]] == [
        f"review:{review_id}"
    ]


def test_global_audit_is_admin_only_filtered_and_redacted(context):  # noqa: F811
    client, engine, _, _, admin, reader = context
    actor = (
        engine.connect()
        .execute(text("SELECT id FROM users WHERE email='p5-admin@example.test'"))
        .scalar_one()
    )
    entity, event = uuid4(), uuid4()
    with engine.begin() as db:
        db.execute(
            text("""INSERT INTO audit_events
          (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
          VALUES (:id,:actor,'review_index.succeeded','ingestion_job',:entity,'phase9-audit',
          CAST(:metadata AS jsonb))"""),
            {
                "id": event,
                "actor": actor,
                "entity": entity,
                "metadata": json.dumps(
                    {"indexed_count": 4, "customer_email": "private@example.test"}
                ),
            },
        )
    assert client.get("/api/v1/audit/events", headers=reader).status_code == 403
    response = client.get(
        "/api/v1/audit/events", headers=admin, params={"action": "review_index.succeeded"}
    )
    assert response.status_code == 200, response.text
    selected = next(row for row in response.json()["items"] if row["id"] == str(event))
    assert selected["actor"] == "p5-admin@example.test"
    assert selected["entity_id"] == str(entity)
    assert selected["metadata"] == {"indexed_count": 4}


def test_controlled_failure_demo_is_persisted_separately(context, monkeypatch):  # noqa: F811
    client, engine, _, _, admin, reader = context
    monkeypatch.setattr("app.evaluation_api.reconcile", lambda *args, **kwargs: None)
    core = evaluation.suite_descriptor()
    assert (
        client.post(
            "/api/v1/evaluations/demonstrations/failure", headers=reader, json={}
        ).status_code
        == 403
    )
    response = client.post("/api/v1/evaluations/demonstrations/failure", headers=admin, json={})
    assert response.status_code == 202, response.text
    with engine.connect() as db:
        suite = db.scalar(
            text("SELECT metadata_json->>'suite' FROM audit_events WHERE entity_id=:run"),
            {"run": response.json()["evaluation_run_id"]},
        )
    assert suite == "core_regression_v1_failure_demo"
    run_evaluation(response.json()["job_id"])
    run = client.get(
        f"/api/v1/evaluations/runs/{response.json()['evaluation_run_id']}", headers=admin
    )
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["suite_name"] == "core_regression_v1_failure_demo"
    assert body["state"] == "succeeded" and body["failed_count"] == 1
    assert body["metrics"]["demonstration"] is True
    assert body["metrics"]["failed_cases"][0]["case_id"] == "demonstration_expected_outcome"
    assert body["dataset_hash"] != core["dataset_hash"]
    assert evaluation.suite_descriptor() == core
