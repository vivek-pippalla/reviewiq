"""Phase 8 offline scoring and disposable PostgreSQL/Redis job contract tests."""

import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from redis import Redis
from rq import Queue
from rq.timeouts import TimerDeathPenalty
from rq.worker import SimpleWorker
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_phase2 import live_config  # noqa: F401
from test_phase5_integration import context  # noqa: F401
from test_phase7 import new_ticket, workflow  # noqa: F401

from app import evaluation, evaluation_work, support
from app.document_work import run_document
from app.evaluation import (
    _evaluate_answer_coverage,
    _evaluate_retrieval,
    _evaluate_support_cases,
    _mrr_at_k,
    _recall_at_k,
)
from app.evaluation_api import validate_evaluation_job
from app.ingestion_dispatch import reconcile
from app.llm_trace import provider_model, provider_usage
from app.settings import Settings


def test_frozen_support_cases_and_invalid_citation_gate() -> None:
    cases = evaluation._read_jsonl(evaluation.FIXTURE_DIR / "core_regression_v1.jsonl")
    metrics, passed, failed, failures = _evaluate_support_cases(cases)
    assert passed == len(cases)
    assert failed == 0
    assert failures == []
    assert metrics["invalid_citation_rejected"] is True


def test_invalid_citation_that_resolves_fails_the_regression_gate(monkeypatch) -> None:
    case = {
        "case_id": "citation-invalid-id-01",
        "task": "citation_resolution",
        "input": {
            "payload": {
                "status": "answered",
                "answer": "A refund is approved.",
                "citations": ["doc:not-consulted"],
            },
            "hits": [
                {
                    "citation_id": "doc:policy-1",
                    "source_id": "policy-1",
                    "excerpt": "A refund requires human review.",
                }
            ],
        },
        "expected": "rejected",
    }
    monkeypatch.setattr(evaluation, "validate_answer", lambda payload, hits: {"status": "answered"})
    metrics, passed, failed, failures = _evaluate_support_cases([case])
    assert metrics["invalid_citation_rejected"] is False
    assert passed == 0 and failed == 1
    assert failures[0]["case_id"] == "citation-invalid-id-01"


def test_retrieval_ranking_metrics_recompute_saved_phase6_evidence() -> None:
    metrics, passed, failed, failures = _evaluate_retrieval()
    assert passed == 12 and failed == 0 and failures == []
    assert metrics["union"]["recall_at_5"] == 1.0
    assert metrics["union"]["mrr_at_10"] == 1.0
    assert metrics["lexical"]["recall_at_5"] == 0.25


def test_ranking_metric_denominators_and_duplicate_hits() -> None:
    assert _recall_at_k(["a", "a", "b"], {"a", "b", "c"}, 2) == pytest.approx(1 / 3)
    assert _mrr_at_k(["x", "a", "b"], {"a", "b"}, 10) == 0.5


def test_answer_coverage_proxy_exposes_omitted_consulted_themes() -> None:
    metrics, passed, failed, failures = _evaluate_answer_coverage()
    assert passed == 1 and failed == 0 and failures == []
    assert metrics["coverage"] == 0.5
    assert metrics["omitted_themes"] == ["afternoon_recharge", "two_hour_drain"]
    assert metrics["human_adjudicated"] is False


def test_prompt_usage_and_manifest_hashes_are_bounded() -> None:
    assert provider_usage({"prompt_eval_count": 18, "eval_count": 3}) == (18, 3)
    assert provider_usage({"prompt_eval_count": -1, "eval_count": True}) == (None, None)
    assert provider_model({"model": "qwen2.5:3b"}, "fallback") == "qwen2.5:3b"
    assert provider_model({"model": "x" * 201}, "fallback") == "fallback"
    descriptor = evaluation.suite_descriptor()
    assert all(len(descriptor[key]) == 64 for key in ("dataset_hash", "config_hash", "model_hash"))
    assert all(len(value) == 64 for value in evaluation.prompt_hashes().values())


def test_knowledge_provider_attempts_persist_complete_redacted_traces(context, monkeypatch) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = context
    uploaded = client.post(
        "/api/v1/documents",
        headers=admin,
        data=dict(logical_document_key="eval-manual", category="manual", product_id=str(product)),
        files={
            "file": (
                "manual.txt",
                b"For battery drain, fully charge and restart the headphones.",
                "text/plain",
            )
        },
    )
    assert uploaded.status_code == 202, uploaded.text
    run_document(uploaded.json()["job_id"])
    approved = client.post(
        f"/api/v1/documents/{uploaded.json()['id']}/approve", headers=admin, json={"approved": True}
    )
    assert approved.status_code == 200, approved.text

    def provider(request, **kwargs):
        request_body = json.loads(request.data)
        question = json.loads(request_body["messages"][1]["content"])
        citation_id = question["evidence"][0]["citation_id"]
        answer = {
            "status": "answered",
            "answer": "Fully charge and restart the headphones.",
            "citations": [citation_id],
        }
        return BytesIO(
            json.dumps(
                {
                    "model": "qwen3.5:2b",
                    "message": {"content": json.dumps(answer)},
                    "prompt_eval_count": 40,
                    "eval_count": 12,
                }
            ).encode()
        )

    monkeypatch.setattr("app.knowledge.urlopen", provider)
    request = {"question": "How do I resolve the battery issue?", "product_id": str(product)}
    success = client.post("/api/v1/knowledge/ask", headers=reader, json=request)
    assert success.status_code == 200, success.text
    assert success.json()["retrieval_run_id"] and success.json()["model_run_id"]

    monkeypatch.setattr(
        "app.knowledge.urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(TimeoutError("api_key=trace-secret")),
    )
    failed = client.post("/api/v1/knowledge/ask", headers=reader, json=request)
    assert failed.status_code == 424
    with engine.connect() as db:
        rows = (
            db.execute(
                text("""SELECT id,request_id,provider,model_name,model_version,prompt_version,prompt_hash,
              input_tokens,output_tokens,latency_ms,status,error_detail_redacted
              FROM model_runs WHERE task='knowledge_answer' ORDER BY started_at""")
            )
            .mappings()
            .all()
        )
        assert len(rows) == 2
        by_status = {row["status"]: row for row in rows}
        succeeded = by_status["succeeded"]
        timed_out = by_status["timeout"]
        assert succeeded["provider"] == "ollama" and succeeded["model_name"] == "qwen3.5:2b"
        assert succeeded["model_version"] == "qwen3.5:2b"
        assert succeeded["prompt_version"] == "knowledge-grounded-1"
        assert len(succeeded["prompt_hash"]) == 64
        assert (succeeded["input_tokens"], succeeded["output_tokens"]) == (40, 12)
        assert succeeded["latency_ms"] is not None
        assert timed_out["input_tokens"] is None and timed_out["output_tokens"] is None
        assert timed_out["latency_ms"] is not None
        assert timed_out["error_detail_redacted"] == "provider_call_or_output_validation_failed"
        assert "trace-secret" not in str(timed_out["error_detail_redacted"])
        retrieval_request = db.execute(
            text("SELECT request_id FROM retrieval_runs WHERE id=:id"),
            {"id": UUID(success.json()["retrieval_run_id"])},
        ).scalar_one()
        assert retrieval_request == succeeded["request_id"]
        assert str(succeeded["id"]) == success.json()["model_run_id"]


def test_support_provider_success_and_invalid_response_traces(workflow, monkeypatch) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = workflow
    responses = iter((True, False))

    def provider(request, **kwargs):
        body = json.loads(request.data)
        success = next(responses)
        if success:
            selected = {
                key: value["enum"][0] for key, value in body["format"]["properties"].items()
            }
            content = json.dumps(selected)
        else:
            content = "api_key=trace-secret"
        return BytesIO(
            json.dumps(
                {
                    "model": "qwen2.5:3b",
                    "done": True,
                    "message": {"content": content},
                    "prompt_eval_count": 21 if success else 13,
                    "eval_count": 7 if success else 2,
                }
            ).encode()
        )

    monkeypatch.setattr(support, "urlopen", provider)
    ticket_id, version = new_ticket(workflow)
    draft_response = client.post(
        f"/api/v1/tickets/{ticket_id}/drafts", headers=admin, json={"ticket_version": version}
    )
    assert draft_response.status_code == 200, draft_response.text
    ticket_id, version = new_ticket(workflow)
    failed = client.post(
        f"/api/v1/tickets/{ticket_id}/drafts", headers=admin, json={"ticket_version": version}
    )
    assert failed.status_code == 424
    with engine.connect() as db:
        rows = (
            db.execute(
                text("""SELECT id,request_id,provider,model_name,model_version,prompt_version,prompt_hash,input_tokens,
              output_tokens,latency_ms,status,error_detail_redacted FROM model_runs
              WHERE task='support_draft' ORDER BY started_at""")
            )
            .mappings()
            .all()
        )
        assert len(rows) == 2
        by_status = {row["status"]: row for row in rows}
        success_trace = by_status["succeeded"]
        failed_trace = by_status["failed"]
        assert success_trace["provider"] == failed_trace["provider"] == "ollama"
        assert success_trace["model_name"] == failed_trace["model_name"] == "qwen2.5:3b"
        assert success_trace["model_version"] == "qwen2.5:3b"
        assert success_trace["prompt_version"] == failed_trace["prompt_version"] == "support-1"
        assert all(len(row["prompt_hash"]) == 64 and row["latency_ms"] is not None for row in rows)
        assert (success_trace["input_tokens"], success_trace["output_tokens"]) == (21, 7)
        assert (failed_trace["input_tokens"], failed_trace["output_tokens"]) == (13, 2)
        assert failed_trace["error_detail_redacted"] == "provider_call_or_output_validation_failed"
        assert "trace-secret" not in str(failed_trace["error_detail_redacted"])
        action = db.execute(
            text("SELECT model_run_id,retrieval_run_id FROM support_actions WHERE id=:id"),
            {"id": UUID(draft_response.json()["action_id"])},
        ).first()
        assert action is not None and str(action.model_run_id) == str(success_trace["id"])
        request_id = db.execute(
            text("SELECT request_id FROM model_runs WHERE id=:id"), {"id": action.model_run_id}
        ).scalar_one()
        assert (
            db.execute(
                text("SELECT request_id FROM retrieval_runs WHERE id=:id"),
                {"id": action.retrieval_run_id},
            ).scalar_one()
            == request_id
        )
        trace_attempts = []
        for row in rows:
            retrieval_id = db.execute(
                text(
                    "SELECT id FROM retrieval_runs WHERE request_id=:request ORDER BY created_at LIMIT 1"
                ),
                {"request": row["request_id"]},
            ).scalar_one()
            trace_attempts.append(
                {
                    "request_id": row["request_id"],
                    "retrieval_run_id": str(retrieval_id),
                    "model_run_id": str(row["id"]),
                    "task": "support_draft",
                    "provider": row["provider"],
                    "model": row["model_name"],
                    "model_version": row["model_version"],
                    "prompt_version": row["prompt_version"],
                    "prompt_sha256": row["prompt_hash"],
                    "provider_reported_input_tokens": row["input_tokens"],
                    "provider_reported_output_tokens": row["output_tokens"],
                    "locally_measured_latency_ms": row["latency_ms"],
                    "status": row["status"],
                    "redacted_error": row["error_detail_redacted"],
                }
            )
        print(
            "PHASE8_TRACE_RESULT="
            + json.dumps(
                {
                    "example_type": "mocked_provider_call_persisted_in_disposable_db",
                    "attempts": trace_attempts,
                },
                sort_keys=True,
            )
        )


def _insert_evaluation_run(db: Session, run_id: UUID, job_id: UUID, actor: UUID) -> None:
    db.execute(
        text("""INSERT INTO evaluation_runs
          (id,job_id,job_kind,suite_name,suite_version,dataset_hash,config_hash,model_hash,
           prompt_hashes,requested_by,request_id)
          VALUES (:id,:job,'evaluation','constraint-probe','1',:dataset,:config,:model,'{}',:actor,'test')"""),
        {
            "id": run_id,
            "job": job_id,
            "dataset": "a" * 64,
            "config": "b" * 64,
            "model": "c" * 64,
            "actor": actor,
        },
    )


def test_sql_suite_and_link_constraints(context) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = context
    with Session(engine) as db, db.begin():
        result = evaluation.run_core_suite(db)
    assert result["metrics"]["gate_passed"] is True
    assert result["case_count"] == result["passed_count"] + result["failed_count"]
    assert result["metrics"]["sql_correctness"]["checks"]["overview_denominator"] is True

    submitted = client.post(
        "/api/v1/evaluations/runs", headers=admin, json={"suite_name": "core_regression_v1"}
    )
    assert submitted.status_code == 202, submitted.text
    accepted = submitted.json()
    job_id = UUID(accepted["job_id"])
    run_id = UUID(accepted["evaluation_run_id"])
    with Session(engine) as db:
        actor = db.execute(
            text("SELECT requested_by FROM ingestion_jobs WHERE id=:id"), {"id": job_id}
        ).scalar_one()
        with pytest.raises(IntegrityError):
            with db.begin_nested():
                db.execute(
                    text("""INSERT INTO evaluation_runs
                      (id,job_id,job_kind,suite_name,suite_version,dataset_hash,config_hash,model_hash,
                       prompt_hashes,requested_by,request_id)
                      VALUES (:id,NULL,'evaluation','null-job-probe','1',:dataset,:config,:model,'{}',:actor,'test')"""),
                    {
                        "id": uuid4(),
                        "dataset": "a" * 64,
                        "config": "b" * 64,
                        "model": "c" * 64,
                        "actor": actor,
                    },
                )
        with pytest.raises(IntegrityError):
            with db.begin_nested():
                _insert_evaluation_run(db, uuid4(), job_id, actor)
        with pytest.raises(IntegrityError):
            with db.begin_nested():
                _insert_evaluation_run(db, uuid4(), uuid4(), actor)

    job = client.get(f"/api/v1/jobs/{job_id}", headers=admin)
    assert job.status_code == 200
    assert job.json()["kind"] == "evaluation"
    with engine.connect() as db:
        counters = db.execute(
            text("""SELECT input_count,accepted_count,rejected_count,duplicate_count,conflict_count
              FROM ingestion_jobs WHERE id=:id"""),
            {"id": job_id},
        ).one()
        assert all(value is None for value in counters)
    records = client.get(f"/api/v1/jobs/{job_id}/records", headers=admin)
    assert records.status_code == 200 and records.json()["items"] == []

    evaluation_work.run_evaluation(str(job_id))
    finished = client.get(f"/api/v1/evaluations/runs/{run_id}", headers=admin)
    assert finished.status_code == 200
    assert finished.json()["state"] == "succeeded"
    assert finished.json()["job_id"] == str(job_id)
    assert finished.json()["metrics"]["gate_passed"] is True
    assert client.get("/api/v1/evaluations/runs", headers=admin).json()["items"][0]["id"] == str(
        run_id
    )
    assert client.get("/api/v1/monitoring/summary", headers=admin).status_code == 200
    with engine.connect() as db:
        ledger = db.execute(
            text("SELECT kind,state,input_count,accepted_count FROM ingestion_jobs WHERE id=:id"),
            {"id": job_id},
        ).one()
        assert ledger.kind == "evaluation" and ledger.state == "succeeded"
        assert ledger.input_count is None and ledger.accepted_count is None
        assert (
            db.execute(
                text("SELECT count(*) FROM ingestion_job_records WHERE job_id=:id"), {"id": job_id}
            ).scalar_one()
            == 0
        )
        assert (
            db.execute(
                text("SELECT count(*) FROM evaluation_runs WHERE job_id=:id"), {"id": job_id}
            ).scalar_one()
            == 1
        )


def test_wrong_kind_is_rejected_by_service_and_database(context) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = context
    with Session(engine) as db, db.begin():
        actor = db.execute(text("SELECT id FROM users WHERE role='admin' LIMIT 1")).scalar_one()
        job_id = uuid4()
        db.execute(
            text("""INSERT INTO ingestion_jobs
              (id,kind,source_system,file_hash,storage_key,requested_by,request_id,input_count,
               accepted_count,rejected_count,duplicate_count,conflict_count)
              VALUES (:id,'reviews_csv','eval-test',:hash,'eval-test.csv',:actor,'test',0,0,0,0,0)"""),
            {"id": job_id, "hash": "f" * 64, "actor": actor},
        )
        with pytest.raises(ValueError, match="evaluation_job_kind_required"):
            validate_evaluation_job(db, job_id)
        with pytest.raises(IntegrityError):
            with db.begin_nested():
                _insert_evaluation_run(db, uuid4(), job_id, actor)


def test_concurrent_identical_submission_conflicts(context) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = context

    def submit() -> int:
        return client.post(
            "/api/v1/evaluations/runs", headers=admin, json={"suite_name": "core_regression_v1"}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(pool.map(lambda _: submit(), range(2)))
    assert statuses == [202, 409]


def test_whole_suite_retry_reconciles_job_and_run(context, monkeypatch) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = context
    submitted = client.post(
        "/api/v1/evaluations/runs", headers=admin, json={"suite_name": "core_regression_v1"}
    )
    assert submitted.status_code == 202
    job_id = UUID(submitted.json()["job_id"])
    run_id = UUID(submitted.json()["evaluation_run_id"])

    original = evaluation_work.run_core_suite
    monkeypatch.setattr(
        evaluation_work,
        "run_core_suite",
        lambda db: (_ for _ in ()).throw(RuntimeError("injected")),
    )
    evaluation_work.run_evaluation(str(job_id))
    with engine.connect() as db:
        assert (
            db.execute(
                text("SELECT state FROM ingestion_jobs WHERE id=:id"), {"id": job_id}
            ).scalar_one()
            == "retry_wait"
        )
        assert (
            db.execute(
                text("SELECT state FROM evaluation_runs WHERE id=:id"), {"id": run_id}
            ).scalar_one()
            == "retry_wait"
        )
        db.commit()
    with engine.begin() as db:
        db.execute(text("UPDATE ingestion_jobs SET dispatch_at=now() WHERE id=:id"), {"id": job_id})
    settings = Settings()
    redis = Redis(host=settings.redis_host, port=settings.redis_port)
    monkeypatch.setattr(evaluation_work, "run_core_suite", original)
    reconcile(engine, Queue(settings.queue_name, connection=redis), job_id=job_id)
    assert (
        client.get(f"/api/v1/evaluations/runs/{run_id}", headers=admin).json()["state"] == "queued"
    )
    evaluation_work.run_evaluation(str(job_id))
    run = client.get(f"/api/v1/evaluations/runs/{run_id}", headers=admin).json()
    assert run["state"] == "succeeded"
    with engine.connect() as db:
        attempts = db.execute(
            text("SELECT attempt,attempt_in_cycle FROM ingestion_jobs WHERE id=:id"), {"id": job_id}
        ).one()
        assert attempts.attempt == 2 and attempts.attempt_in_cycle == 2
        assert (
            db.execute(
                text("SELECT count(*) FROM ingestion_job_records WHERE job_id=:id"), {"id": job_id}
            ).scalar_one()
            == 0
        )


def test_evaluation_final_failure_is_mirrored_without_ingestion_rows(context, monkeypatch) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = context
    submitted = client.post(
        "/api/v1/evaluations/runs", headers=admin, json={"suite_name": "core_regression_v1"}
    )
    assert submitted.status_code == 202
    job_id = UUID(submitted.json()["job_id"])
    run_id = UUID(submitted.json()["evaluation_run_id"])
    monkeypatch.setattr(
        evaluation_work,
        "run_core_suite",
        lambda db: (_ for _ in ()).throw(RuntimeError("injected")),
    )
    settings = Settings()
    queue = Queue(
        settings.queue_name, connection=Redis(host=settings.redis_host, port=settings.redis_port)
    )
    for attempt in range(1, 4):
        evaluation_work.run_evaluation(str(job_id))
        expected = "failed" if attempt == 3 else "retry_wait"
        with engine.connect() as db:
            assert (
                db.execute(
                    text("SELECT state FROM ingestion_jobs WHERE id=:id"), {"id": job_id}
                ).scalar_one()
                == expected
            )
            assert (
                db.execute(
                    text("SELECT state FROM evaluation_runs WHERE id=:id"), {"id": run_id}
                ).scalar_one()
                == expected
            )
            db.commit()
        if attempt < 3:
            with engine.begin() as db:
                db.execute(
                    text("UPDATE ingestion_jobs SET dispatch_at=now() WHERE id=:id"), {"id": job_id}
                )
            reconcile(engine, queue, job_id=job_id)

    view = client.get(f"/api/v1/evaluations/runs/{run_id}", headers=admin).json()
    assert view["state"] == "failed" and view["error_code"] == "evaluation_execution_failed"
    assert view["metrics"] is None and view["case_count"] is None
    with engine.connect() as db:
        counts = db.execute(
            text(
                "SELECT input_count,accepted_count,rejected_count FROM ingestion_jobs WHERE id=:id"
            ),
            {"id": job_id},
        ).one()
        assert (
            counts.input_count is None
            and counts.accepted_count is None
            and counts.rejected_count is None
        )
        assert (
            db.execute(
                text("SELECT count(*) FROM ingestion_job_records WHERE job_id=:id"), {"id": job_id}
            ).scalar_one()
            == 0
        )


def test_authenticated_run_executes_on_shared_rq_ledger(context) -> None:  # noqa: F811
    client, engine, product, other, admin, reader = context
    settings = Settings()
    connection = Redis(host=settings.redis_host, port=settings.redis_port)
    queue = Queue(settings.queue_name, connection=connection)
    queue.empty()

    accepted = client.post(
        "/api/v1/evaluations/runs", headers=admin, json={"suite_name": "core_regression_v1"}
    )
    assert accepted.status_code == 202, accepted.text
    job_id = UUID(accepted.json()["job_id"])
    run_id = UUID(accepted.json()["evaluation_run_id"])
    assert queue.count == 1
    worker = SimpleWorker([queue], connection=connection, log_job_description=False)
    worker.death_penalty_class = TimerDeathPenalty
    assert worker.work(burst=True)

    response = client.get(f"/api/v1/evaluations/runs/{run_id}", headers=admin)
    assert response.status_code == 200, response.text
    run_view = response.json()
    assert run_view["state"] == "succeeded"
    assert run_view["job_id"] == str(job_id)
    assert run_view["case_count"] == 48
    assert run_view["passed_count"] == 48
    assert run_view["failed_count"] == 0
    assert run_view["metrics"]["gate_passed"] is True
    assert run_view["metrics"]["sql_correctness"]["checks"]["overview_denominator"] is True

    with engine.connect() as db:
        ledger = (
            db.execute(
                text("""SELECT j.kind,j.state AS job_state,j.input_count,j.accepted_count,
                j.rejected_count,j.duplicate_count,j.conflict_count,e.job_id,
                e.state AS run_state,e.dataset_hash,e.config_hash,e.model_hash,e.environment
              FROM ingestion_jobs j JOIN evaluation_runs e ON e.job_id=j.id WHERE j.id=:id"""),
                {"id": job_id},
            )
            .mappings()
            .one()
        )
        assert ledger["kind"] == "evaluation"
        assert ledger["job_state"] == ledger["run_state"] == "succeeded"
        assert all(
            ledger[key] is None
            for key in (
                "input_count",
                "accepted_count",
                "rejected_count",
                "duplicate_count",
                "conflict_count",
            )
        )
        assert all(
            len(ledger[key].strip()) == 64 for key in ("dataset_hash", "config_hash", "model_hash")
        )
        assert ledger["environment"]["postgresql"].startswith("PostgreSQL")
        assert (
            db.execute(
                text("SELECT count(*) FROM ingestion_job_records WHERE job_id=:id"),
                {"id": job_id},
            ).scalar_one()
            == 0
        )
        assert (
            db.execute(
                text("SELECT count(*) FROM evaluation_runs WHERE job_id=:id"),
                {"id": job_id},
            ).scalar_one()
            == 1
        )

    print(
        "PHASE8_RQ_RESULT="
        + json.dumps(
            {
                "job_id": str(job_id),
                "evaluation_run_id": str(run_id),
                "state": run_view["state"],
                "case_count": run_view["case_count"],
                "passed_count": run_view["passed_count"],
                "failed_count": run_view["failed_count"],
                "dataset_hash": run_view["dataset_hash"],
                "config_hash": run_view["config_hash"],
                "model_hash": run_view["model_hash"],
                "metrics": run_view["metrics"],
                "environment": ledger["environment"],
            },
            sort_keys=True,
        )
    )
