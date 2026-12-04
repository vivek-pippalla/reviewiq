"""RQ worker for Phase 8 evaluations on the shared Phase 3 job ledger."""

import json
import logging
from time import perf_counter
from uuid import UUID, uuid4

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import make_engine
from app.evaluation import prompt_hashes, run_core_suite, run_failure_demo
from app.settings import Settings

logger = logging.getLogger(__name__)
LEASE_SECONDS = 180


def _audit(
    db: Session,
    *,
    actor: UUID,
    request_id: str,
    run_id: UUID,
    event: str,
    metadata: dict[str, object],
) -> None:
    db.execute(
        text("""INSERT INTO audit_events
          (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
          VALUES (:id,:actor,:event,'evaluation_run',:run,:request,CAST(:metadata AS jsonb))"""),
        {
            "id": uuid4(),
            "actor": actor,
            "event": event,
            "run": run_id,
            "request": request_id,
            "metadata": json.dumps(metadata, sort_keys=True),
        },
    )


def claim(engine: Engine, job_id: UUID, token: UUID) -> tuple[UUID, UUID, str] | None:
    """Claim the whole evaluation suite and mirror its state atomically."""
    with Session(engine) as db, db.begin():
        job = (
            db.execute(
                text("""UPDATE ingestion_jobs SET state='running',attempt=attempt+1,
                  attempt_in_cycle=attempt_in_cycle+1,lease_token=:token,
                  lease_until=clock_timestamp()+:lease*interval '1 second',
                  started_at=COALESCE(started_at,now()),ended_at=NULL,last_error_code=NULL
                  WHERE id=:id AND kind='evaluation' AND state='queued' AND attempt_in_cycle<3
                  RETURNING requested_by,request_id"""),
                {"id": job_id, "token": token, "lease": LEASE_SECONDS},
            )
            .mappings()
            .first()
        )
        if job is None:
            return None
        run = (
            db.execute(
                text("""UPDATE evaluation_runs SET state='running',started_at=COALESCE(started_at,now()),
                  ended_at=NULL,error_code=NULL WHERE job_id=:job AND state IN ('queued','retry_wait')
                  RETURNING id"""),
                {"job": job_id},
            )
            .mappings()
            .first()
        )
        if run is None:
            raise RuntimeError("evaluation_run_missing")
        run_id = run["id"]
        _audit(
            db,
            actor=job["requested_by"],
            request_id=job["request_id"],
            run_id=run_id,
            event="evaluation.started",
            metadata={"job_id": str(job_id)},
        )
        return run_id, job["requested_by"], job["request_id"]


def _complete(engine: Engine, job_id: UUID, token: UUID, run_id: UUID) -> bool:
    started = perf_counter()
    with Session(engine) as db, db.begin():
        run = (
            db.execute(
                text("""SELECT e.*,j.requested_by,j.request_id AS job_request_id
                  FROM evaluation_runs e JOIN ingestion_jobs j ON j.id=e.job_id
                  WHERE e.id=:run AND e.job_id=:job AND e.state='running'
                    AND j.state='running' AND j.lease_token=:token
                    AND j.lease_until>clock_timestamp() FOR UPDATE OF e,j"""),
                {"run": run_id, "job": job_id, "token": token},
            )
            .mappings()
            .first()
        )
        if run is None:
            return False
        result = (
            run_failure_demo(db)
            if run["suite_name"] == "core_regression_v1_failure_demo"
            else run_core_suite(db)
        )
        descriptor = result["descriptor"]
        if any(
            descriptor[key] != run[column]
            for key, column in (
                ("suite_name", "suite_name"),
                ("suite_version", "suite_version"),
                ("dataset_hash", "dataset_hash"),
                ("config_hash", "config_hash"),
                ("model_hash", "model_hash"),
            )
        ):
            raise RuntimeError("evaluation_inputs_changed")
        stored_prompts = run["prompt_hashes"]
        actual_prompts = prompt_hashes()
        if stored_prompts != actual_prompts:
            raise RuntimeError("evaluation_prompt_inputs_changed")

        db.execute(
            text("""UPDATE ingestion_jobs SET state='succeeded',lease_token=NULL,
              lease_until=NULL,ended_at=now(),last_error_code=NULL
              WHERE id=:id AND state='running' AND lease_token=:token"""),
            {"id": job_id, "token": token},
        )
        db.execute(
            text("""UPDATE evaluation_runs SET state='succeeded',metrics=CAST(:metrics AS jsonb),
              case_count=:cases,passed_count=:passed,failed_count=:failed,
              environment=CAST(:environment AS jsonb),ended_at=now(),error_code=NULL
              WHERE id=:id AND job_id=:job AND state='running'"""),
            {
                "id": run_id,
                "job": job_id,
                "metrics": json.dumps(result["metrics"], sort_keys=True),
                "cases": result["case_count"],
                "passed": result["passed_count"],
                "failed": result["failed_count"],
                "environment": json.dumps(result["environment"], sort_keys=True),
            },
        )
        _audit(
            db,
            actor=run["requested_by"],
            request_id=run["job_request_id"],
            run_id=run_id,
            event="evaluation.succeeded",
            metadata={
                "job_id": str(job_id),
                "case_count": result["case_count"],
                "gate_passed": bool(result["metrics"]["gate_passed"]),
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
    return True


def _fail(engine: Engine, job_id: UUID, token: UUID, run_id: UUID) -> None:
    with Session(engine) as db, db.begin():
        job = (
            db.execute(
                text("""UPDATE ingestion_jobs SET
                  state=CASE WHEN attempt_in_cycle>=3 THEN 'failed' ELSE 'retry_wait' END,
                  lease_token=NULL,lease_until=NULL,last_error_code='evaluation_execution_failed',
                  ended_at=CASE WHEN attempt_in_cycle>=3 THEN now() ELSE NULL END,
                  dispatch_at=now()+(power(2,attempt_in_cycle)+0.5)*interval '1 second'
                  WHERE id=:id AND kind='evaluation' AND state='running' AND lease_token=:token
                  RETURNING state,requested_by,request_id,attempt_in_cycle"""),
                {"id": job_id, "token": token},
            )
            .mappings()
            .first()
        )
        if job is None:
            return
        db.execute(
            text("""UPDATE evaluation_runs SET state=CAST(:state AS varchar(16)),
              error_code='evaluation_execution_failed',
              ended_at=CASE WHEN CAST(:state AS varchar(16))='failed' THEN now() ELSE NULL END
              WHERE id=:id AND job_id=:job AND state='running'"""),
            {"state": job["state"], "id": run_id, "job": job_id},
        )
        _audit(
            db,
            actor=job["requested_by"],
            request_id=job["request_id"],
            run_id=run_id,
            event=f"evaluation.{job['state']}",
            metadata={"job_id": str(job_id), "attempt_in_cycle": job["attempt_in_cycle"]},
        )


def run_evaluation(job_id: str) -> None:
    """Run the entire suite once; the shared DB ledger schedules whole-suite retries."""
    settings = Settings()
    engine = make_engine(settings)
    identity, token = UUID(job_id), uuid4()
    claim_result: tuple[UUID, UUID, str] | None = None
    try:
        claim_result = claim(engine, identity, token)
        if claim_result is None:
            return
        run_id, _, _ = claim_result
        try:
            _complete(engine, identity, token, run_id)
        except Exception:
            try:
                _fail(engine, identity, token, run_id)
            except SQLAlchemyError as error:
                original = getattr(error, "orig", None)
                diagnostic = getattr(original, "diag", None)
                logger.warning(
                    "%s",
                    json.dumps(
                        {
                            "event": "evaluation_failure_reconcile_deferred",
                            "job_id": str(identity),
                            "error_type": type(error).__name__,
                            "sqlstate": getattr(original, "sqlstate", None),
                            "constraint": getattr(diagnostic, "constraint_name", None),
                        },
                        sort_keys=True,
                    ),
                )
            logger.warning(
                "%s",
                json.dumps(
                    {
                        "event": "evaluation_attempt_failed",
                        "job_id": str(identity),
                        "evaluation_run_id": str(run_id),
                        "error_code": "evaluation_execution_failed",
                    },
                    sort_keys=True,
                ),
            )
    except SQLAlchemyError:
        logger.warning(
            "%s",
            json.dumps({"event": "evaluation_database_unavailable", "job_id": str(identity)}),
        )
    finally:
        engine.dispose()
