import json
import logging
from uuid import UUID, uuid4

from redis.exceptions import RedisError
from rq import Queue
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ingestion_work import fail_attempt

logger = logging.getLogger(__name__)


def reconcile(
    engine: Engine, queue: Queue, *, job_id: UUID | None = None, include_nlp: bool = False
) -> None:
    try:
        with Session(engine) as db, db.begin():
            if job_id is None:
                expired = db.execute(
                    text("""
                    SELECT id, lease_token,kind,requested_by,request_id FROM ingestion_jobs
                    WHERE state='running' AND lease_until<=clock_timestamp()
                      AND (kind IN ('reviews_csv','tickets_csv','documents','evaluation','review_index') OR (:nlp AND kind='enrichment'))
                    ORDER BY lease_until LIMIT 20 FOR UPDATE SKIP LOCKED
                """),
                    {"nlp": include_nlp},
                ).all()
                for identity, token, kind, actor, request_id in expired:
                    if kind == "evaluation":
                        state = db.execute(
                            text("""UPDATE ingestion_jobs SET
                              state=CASE WHEN attempt_in_cycle>=3 THEN 'failed' ELSE 'retry_wait' END,
                              lease_until=NULL,lease_token=NULL,last_error_code='evaluation_worker_interrupted',
                              ended_at=CASE WHEN attempt_in_cycle>=3 THEN now() ELSE NULL END,
                              dispatch_at=now()+(power(2,attempt_in_cycle)+0.5)*interval '1 second'
                              WHERE id=:id AND kind='evaluation' AND state='running' RETURNING state"""),
                            {"id": identity},
                        ).scalar_one_or_none()
                        run_id = db.execute(
                            text("SELECT id FROM evaluation_runs WHERE job_id=:id"),
                            {"id": identity},
                        ).scalar_one_or_none()
                        if run_id is not None and state is not None:
                            db.execute(
                                text("""UPDATE evaluation_runs SET state=CAST(:state AS varchar(16)),
                                  error_code='evaluation_worker_interrupted',
                                  ended_at=CASE WHEN CAST(:state AS varchar(16))='failed'
                                    THEN now() ELSE NULL END
                                  WHERE id=:run AND state='running'"""),
                                {"state": state, "run": run_id},
                            )
                            db.execute(
                                text("""INSERT INTO audit_events
                                  (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
                                  VALUES (:id,:actor,:event,'evaluation_run',:run,:request,
                                    CAST(:metadata AS jsonb))"""),
                                {
                                    "id": uuid4(),
                                    "actor": actor,
                                    "event": f"evaluation.{state}",
                                    "run": run_id,
                                    "request": request_id,
                                    "metadata": json.dumps(
                                        {"job_id": str(identity), "reason": "lease_expired"}
                                    ),
                                },
                            )
                        continue
                    db.execute(
                        text("""UPDATE model_runs SET status='failed',ended_at=now(),
                        error_code='worker_interrupted' WHERE job_id=:id AND status='started'"""),
                        {"id": identity},
                    )
                    fail_attempt(db, identity, token, "lease_expired")
            pending = db.execute(
                text("""
                WITH eligible AS (
                    SELECT id FROM ingestion_jobs WHERE state IN ('queued','retry_wait')
                    AND (kind IN ('reviews_csv','tickets_csv','documents','evaluation','review_index') OR (:nlp AND kind='enrichment'))
                    AND attempt_in_cycle<3
                    AND dispatch_at<=clock_timestamp() AND (CAST(:id AS uuid) IS NULL OR id=:id)
                    ORDER BY dispatch_at,created_at LIMIT 20 FOR UPDATE SKIP LOCKED
                )
                UPDATE ingestion_jobs j SET dispatch_at=clock_timestamp() + interval '30 seconds',
                  state=CASE WHEN j.state='retry_wait' THEN 'queued' ELSE j.state END
                FROM eligible e WHERE j.id=e.id RETURNING j.id,j.kind
            """),
                {"id": job_id, "nlp": include_nlp},
            ).all()
            for identity, kind in pending:
                if kind == "evaluation":
                    db.execute(
                        text("""UPDATE evaluation_runs SET state='queued',error_code=NULL
                          WHERE job_id=:id AND state='retry_wait'"""),
                        {"id": identity},
                    )
        for identity, kind in pending:
            try:
                queue.enqueue(
                    "app.enrichment.run_enrichment"
                    if kind == "enrichment"
                    else "app.document_work.run_document"
                    if kind == "documents"
                    else "app.evaluation_work.run_evaluation"
                    if kind == "evaluation"
                    else "app.review_retrieval.run_index_job"
                    if kind == "review_index"
                    else "app.ingestion_work.run_upload",
                    str(identity),
                    job_id=uuid4().hex,
                    job_timeout=900 if kind in {"enrichment", "documents"} else 120,
                    ttl=29,
                    result_ttl=30,
                    failure_ttl=30,
                )
            except RedisError:
                logger.warning("ingestion_enqueue_deferred")
                break
    except SQLAlchemyError:
        logger.warning("ingestion_reconciliation_deferred")
