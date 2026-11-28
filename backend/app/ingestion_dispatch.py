import logging
from uuid import UUID, uuid4

from redis.exceptions import RedisError
from rq import Queue
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ingestion_work import fail_attempt

logger = logging.getLogger(__name__)


def reconcile(engine: Engine, queue: Queue, *, job_id: UUID | None = None) -> None:
    try:
        with Session(engine) as db, db.begin():
            if job_id is None:
                expired = db.execute(
                    text("""
                    SELECT id, lease_token FROM ingestion_jobs
                    WHERE state='running' AND lease_until<=clock_timestamp()
                      AND kind IN ('reviews_csv','tickets_csv')
                    ORDER BY lease_until LIMIT 20 FOR UPDATE SKIP LOCKED
                """)
                ).all()
                for identity, token in expired:
                    fail_attempt(db, identity, token, "lease_expired")
            pending = (
                db.execute(
                    text("""
                WITH eligible AS (
                    SELECT id FROM ingestion_jobs WHERE state IN ('queued','retry_wait')
                    AND kind IN ('reviews_csv','tickets_csv') AND attempt_in_cycle<3
                    AND dispatch_at<=clock_timestamp() AND (CAST(:id AS uuid) IS NULL OR id=:id)
                    ORDER BY dispatch_at,created_at LIMIT 20 FOR UPDATE SKIP LOCKED
                )
                UPDATE ingestion_jobs j SET dispatch_at=clock_timestamp() + interval '30 seconds',
                  state=CASE WHEN j.state='retry_wait' THEN 'queued' ELSE j.state END
                FROM eligible e WHERE j.id=e.id RETURNING j.id
            """),
                    {"id": job_id},
                )
                .scalars()
                .all()
            )
        for identity in pending:
            try:
                queue.enqueue(
                    "app.ingestion_work.run_upload",
                    str(identity),
                    job_id=uuid4().hex,
                    job_timeout=120,
                    ttl=29,
                    result_ttl=30,
                    failure_ttl=30,
                )
            except RedisError:
                logger.warning("ingestion_enqueue_deferred")
                break
    except SQLAlchemyError:
        logger.warning("ingestion_reconciliation_deferred")
