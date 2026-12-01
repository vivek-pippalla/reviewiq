import logging
from random import uniform
from uuid import UUID, uuid4

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import make_engine
from app.ingestion_csv import MAX_BYTES, CsvProblem, normalize, parse_csv
from app.ingestion_repo import audit_job, one, persist_row
from app.ingestion_storage import read_upload
from app.settings import Settings

LEASE = 60
BATCH_SIZE = 50
logger = logging.getLogger(__name__)


def claim(engine: Engine, job_id: UUID, token: UUID) -> bool:
    with Session(engine) as db, db.begin():
        job = one(
            db,
            """
            UPDATE ingestion_jobs SET state='running', attempt=attempt+1,
              attempt_in_cycle=attempt_in_cycle+1, lease_token=:token,
              lease_until=clock_timestamp() + :lease * interval '1 second',
              started_at=COALESCE(started_at, now()), ended_at=NULL, last_error_code=NULL
            WHERE id=:id AND state='queued' AND attempt_in_cycle<3
              AND kind IN ('reviews_csv','tickets_csv','documents') RETURNING *
        """,
            id=job_id,
            token=token,
            lease=LEASE,
        )
        if job is None:
            return False
        audit_job(db, job, "ingestion.started")
        return True


def fail_attempt(
    db: Session, job_id: UUID, token: UUID, code: str, *, permanent: bool = False
) -> None:
    job = one(
        db,
        """
        UPDATE ingestion_jobs
        SET state=CASE WHEN :permanent OR attempt_in_cycle>=3 THEN 'failed' ELSE 'retry_wait' END,
            lease_until=NULL, lease_token=NULL, last_error_code=:code,
            ended_at=CASE WHEN :permanent OR attempt_in_cycle>=3 THEN now() ELSE NULL END,
            dispatch_at=now() + (power(2, attempt_in_cycle) + :jitter) * interval '1 second'
        WHERE id=:id AND state='running' AND lease_token=:token RETURNING *
    """,
        id=job_id,
        token=token,
        code=code,
        permanent=permanent,
        jitter=uniform(0, 1),
    )
    if job is not None:
        audit_job(db, job, f"ingestion.{job['state']}")


def refresh_counts(db: Session, job_id: UUID) -> None:
    db.execute(
        text("""
        UPDATE ingestion_jobs SET
          accepted_count=c.a,rejected_count=c.r,duplicate_count=c.d,conflict_count=c.c
        FROM (SELECT count(*) FILTER (WHERE outcome='accepted') a,
                     count(*) FILTER (WHERE outcome='rejected') r,
                     count(*) FILTER (WHERE outcome='duplicate') d,
                     count(*) FILTER (WHERE outcome='conflict') c
              FROM ingestion_job_records WHERE job_id=:id) c WHERE id=:id
    """),
        {"id": job_id},
    )


def process(engine: Engine, config: Settings, job_id: UUID, token: UUID) -> None:
    with Session(engine) as db:
        job = one(
            db,
            """
            SELECT * FROM ingestion_jobs WHERE id=:id AND lease_token=:token
              AND state='running' AND lease_until>clock_timestamp()
        """,
            id=job_id,
            token=token,
        )
        if job is None:
            return
    data = read_upload(config.upload_dir, job["storage_key"], job["file_hash"], MAX_BYTES)
    rows = parse_csv(data, job["kind"], allow_bom=config.csv_allow_bom)
    if len(rows) != job["input_count"]:
        raise ValueError("row count mismatch")
    for start in range(0, len(rows), BATCH_SIZE):
        with Session(engine) as db, db.begin():
            locked = one(
                db,
                """
                SELECT id FROM ingestion_jobs WHERE id=:id AND lease_token=:token
                  AND state='running' AND lease_until>clock_timestamp() FOR UPDATE
            """,
                id=job_id,
                token=token,
            )
            if locked is None:
                return
            done = set(
                db.execute(
                    text("""
                SELECT row_number FROM ingestion_job_records
                WHERE job_id=:id AND row_number BETWEEN :first AND :last
            """),
                    dict(id=job_id, first=start + 1, last=start + BATCH_SIZE),
                ).scalars()
            )
            for number, raw in enumerate(rows[start : start + BATCH_SIZE], start + 1):
                if number in done:
                    continue
                source_id = None
                try:
                    row = normalize(raw, job["kind"])
                    source_id = row.source_id
                    outcome, record_id, code = persist_row(db, job, row)
                except CsvProblem as exc:
                    outcome, record_id, code = "rejected", None, exc.code
                db.execute(
                    text("""
                    INSERT INTO ingestion_job_records
                      (job_id,job_kind,row_number,source_id,outcome,record_id,error_code)
                    VALUES (:job,:kind,:n,:sid,:outcome,:record,:code)
                """),
                    dict(
                        job=job_id,
                        kind=job["kind"],
                        n=number,
                        sid=source_id,
                        outcome=outcome,
                        record=record_id,
                        code=code,
                    ),
                )
            refresh_counts(db, job_id)
            if start + BATCH_SIZE < len(rows):
                db.execute(
                    text("""
                    UPDATE ingestion_jobs SET lease_until=clock_timestamp() + :lease * interval '1 second'
                    WHERE id=:id
                """),
                    dict(id=job_id, lease=LEASE),
                )
            else:
                final = one(
                    db,
                    """
                    UPDATE ingestion_jobs
                    SET state=CASE WHEN rejected_count+conflict_count>0 THEN 'partial' ELSE 'succeeded' END,
                        lease_until=NULL,lease_token=NULL,ended_at=now() WHERE id=:id RETURNING *
                """,
                    id=job_id,
                )
                if final is not None:
                    audit_job(db, final, f"ingestion.{final['state']}")


def run_upload(job_id: str) -> None:
    config = Settings()
    engine = make_engine(config)
    identity, token = UUID(job_id), uuid4()
    try:
        if not claim(engine, identity, token):
            return
        try:
            process(engine, config, identity, token)
        except (ValueError, FileNotFoundError):
            with Session(engine) as db, db.begin():
                fail_attempt(db, identity, token, "invalid_stored_upload", permanent=True)
        except (OSError, SQLAlchemyError):
            with Session(engine) as db, db.begin():
                fail_attempt(db, identity, token, "ingestion_dependency_error")
    except SQLAlchemyError:
        # The database lease remains recoverable. Do not emit statement or payload details.
        logger.warning("ingestion_database_unavailable")
    finally:
        engine.dispose()
