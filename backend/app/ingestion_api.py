import hashlib
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from pydantic import BaseModel, Field
from rq import Queue
from sqlalchemy import Engine, text

from app.ingestion_csv import MAX_BYTES, CsvProblem, optional_text, parse_csv, source_identifier
from app.ingestion_dispatch import reconcile
from app.ingestion_repo import audit_job, insert_ticket, one, upload_job
from app.ingestion_storage import store_upload
from app.ingestion_work import refresh_counts
from app.models import User
from app.routes import DB, Admin, Authenticated
from app.schemas import Input
from app.settings import Settings

router = APIRouter(prefix="/api/v1")
Outcome = Literal["accepted", "rejected", "duplicate", "conflict"]
State = Literal["queued", "running", "retry_wait", "succeeded", "partial", "failed", "cancelled"]
Kind = Literal[
    "reviews_csv", "tickets_csv", "documents", "enrichment", "evaluation", "review_index"
]


class AcceptedJob(BaseModel):
    job_id: UUID
    state: State


class JobView(BaseModel):
    id: UUID
    kind: Kind
    state: State
    source_system: str
    file_hash: str | None
    job_variant: str
    parent_job_id: UUID | None
    attempt: int
    lease_until: datetime | None
    requested_by: UUID
    request_id: str
    input_count: int | None
    accepted_count: int | None
    rejected_count: int | None
    duplicate_count: int | None
    conflict_count: int | None
    result_count: int | None = None
    last_error_code: str | None
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None


class JobPage(BaseModel):
    items: list[JobView]
    next_cursor: UUID | None


class JobRecord(BaseModel):
    row_number: int
    source_id: str | None
    outcome: Outcome
    error_code: str | None
    record_id: UUID | None


class RecordPage(BaseModel):
    items: list[JobRecord]
    next_cursor: int | None


class RetryJob(Input):
    mode: Literal["failed_only", "reprocess"]
    pipeline_version: str | None = Field(default=None, max_length=200)


class TicketCreate(Input):
    product_id: UUID
    ticket_text: str = Field(min_length=1, max_length=20_000)
    mock_order_reference: str | None = Field(default=None, max_length=128)
    external_ticket_id: str | None = Field(default=None, max_length=128)


class TicketView(BaseModel):
    id: UUID
    product_id: UUID
    source_system: str
    external_ticket_id: str | None
    status: str


Source = Annotated[str, Form(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")]
Key = Annotated[str | None, Form(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")]
HeaderKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$"),
]
Cursor = Annotated[int | None, Query(ge=1)]
Limit = Annotated[int, Query(ge=1, le=100)]


def dispatch(request: Request, identity: UUID) -> None:
    config: Settings = request.app.state.settings
    engine: Engine = request.app.state.engine
    reconcile(
        engine, Queue(config.queue_name, connection=request.app.state.login_redis), job_id=identity
    )


def accept(response: Response, identity: UUID, state: State) -> AcceptedJob:
    response.headers["Location"] = f"/api/v1/jobs/{identity}"
    return AcceptedJob(job_id=identity, state=state)


def upload(
    request: Request,
    response: Response,
    db: DB,
    user: User,
    file: UploadFile,
    kind: str,
    source: str,
    key: str | None,
) -> AcceptedJob:
    required_role = "analyst" if kind == "reviews_csv" else "support"
    if user.role not in {"admin", required_role}:
        raise HTTPException(403)
    if file.content_type not in {
        "text/csv",
        "application/csv",
        "text/plain",
        "application/vnd.ms-excel",
        "application/octet-stream",
    }:
        raise CsvProblem("unsupported_file_type", 415)
    config: Settings = request.app.state.settings
    data = file.file.read(MAX_BYTES + 1)
    count = len(parse_csv(data, kind, allow_bom=config.csv_allow_bom))
    identity = uuid4()
    digest = hashlib.sha256(data).hexdigest()
    try:
        storage_key = store_upload(config.upload_dir, identity, data)
    except OSError:
        raise CsvProblem("upload_storage_unavailable", 503) from None
    try:
        job = upload_job(
            db,
            kind,
            source,
            digest,
            identity,
            storage_key,
            count,
            user.id,
            request.state.request_id,
            key,
            user.role == "admin",
        )
        if job["id"] == identity:
            audit_job(db, job, "ingestion.queued")
        else:
            (config.upload_dir / storage_key).unlink(missing_ok=True)
    except Exception:
        (config.upload_dir / storage_key).unlink(missing_ok=True)
        raise
    # Do not remove the file on an ambiguous commit failure. The ledger may reference it.
    db.commit()
    if job["state"] in {"queued", "retry_wait"}:
        dispatch(request, job["id"])
    return accept(response, job["id"], job["state"])


@router.post("/ingestions/reviews", status_code=202)
def reviews_csv(
    request: Request,
    response: Response,
    db: DB,
    user: Authenticated,
    file: Annotated[UploadFile, File()],
    source_system: Source,
    idempotency_key: Key = None,
) -> AcceptedJob:
    return upload(request, response, db, user, file, "reviews_csv", source_system, idempotency_key)


@router.post("/ingestions/tickets", status_code=202)
def tickets_csv(
    request: Request,
    response: Response,
    db: DB,
    user: Authenticated,
    file: Annotated[UploadFile, File()],
    source_system: Source,
    idempotency_key: Key = None,
) -> AcceptedJob:
    return upload(request, response, db, user, file, "tickets_csv", source_system, idempotency_key)


@router.get("/jobs")
def list_jobs(
    db: DB,
    user: Admin,
    cursor: UUID | None = None,
    limit: Limit = 20,
    state: State | None = None,
    kind: Kind | None = None,
) -> JobPage:
    if (
        cursor is not None
        and one(db, "SELECT id FROM ingestion_jobs WHERE id=:id", id=cursor) is None
    ):
        raise CsvProblem("invalid_cursor")
    rows = (
        db.execute(
            text("""
        SELECT * FROM ingestion_jobs j WHERE (CAST(:state AS varchar) IS NULL OR j.state=:state)
          AND (CAST(:kind AS varchar) IS NULL OR j.kind=:kind)
          AND (CAST(:cursor AS uuid) IS NULL OR (j.created_at,j.id) <
              (SELECT created_at,id FROM ingestion_jobs WHERE id=:cursor))
        ORDER BY j.created_at DESC,j.id DESC LIMIT :n
    """),
            dict(cursor=cursor, state=state, kind=kind, n=limit + 1),
        )
        .mappings()
        .all()
    )
    return JobPage(
        items=[JobView.model_validate(row) for row in rows[:limit]],
        next_cursor=rows[limit - 1]["id"] if len(rows) > limit else None,
    )


def visible_job(db: DB, user: User, identity: UUID) -> JobView:
    job = one(db, "SELECT * FROM ingestion_jobs WHERE id=:id", id=identity)
    if job is None or (job["requested_by"] != user.id and user.role != "admin"):
        raise HTTPException(404)
    return JobView.model_validate(job)


@router.get("/jobs/{job_id}", response_model_exclude_none=True)
def job_status(db: DB, user: Authenticated, job_id: UUID) -> JobView:
    return visible_job(db, user, job_id)


@router.get("/jobs/{job_id}/records")
def job_records(
    db: DB,
    user: Authenticated,
    job_id: UUID,
    outcome: Outcome | None = None,
    cursor: Cursor = None,
    limit: Limit = 20,
) -> RecordPage:
    visible_job(db, user, job_id)
    rows = (
        db.execute(
            text("""
        SELECT row_number,source_id,outcome,error_code,record_id FROM ingestion_job_records
        WHERE job_id=:id AND row_number>:cursor
          AND (CAST(:outcome AS varchar) IS NULL OR outcome=:outcome)
        ORDER BY row_number LIMIT :n
    """),
            dict(id=job_id, cursor=cursor or 0, outcome=outcome, n=limit + 1),
        )
        .mappings()
        .all()
    )
    return RecordPage(
        items=[JobRecord.model_validate(row) for row in rows[:limit]],
        next_cursor=rows[limit - 1]["row_number"] if len(rows) > limit else None,
    )


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_job(
    request: Request, response: Response, db: DB, user: Admin, job_id: UUID, data: RetryJob
) -> AcceptedJob:
    job = one(db, "SELECT * FROM ingestion_jobs WHERE id=:id FOR UPDATE", id=job_id)
    if job is None:
        raise HTTPException(404)
    if job["kind"] == "enrichment":
        from app.enrichment import request_enrichment

        if job["state"] not in {"failed", "partial", "succeeded"} or (
            data.mode == "failed_only" and job["state"] == "succeeded"
        ):
            raise CsvProblem("retry_not_eligible", 409)
        pipeline = data.pipeline_version or job["pipeline_version"]
        if data.mode == "failed_only" and pipeline != job["pipeline_version"]:
            raise CsvProblem("retry_pipeline_mismatch")
        if not pipeline.strip() or len(pipeline) > 200:
            raise CsvProblem("invalid_pipeline_version")
        child = request_enrichment(
            db,
            job["review_id"],
            pipeline,
            user.id,
            request.state.request_id,
            force=True,
            parent=job_id if data.mode == "failed_only" else None,
        )
        db.commit()
        return accept(response, child["id"], child["state"])
    if data.mode != "failed_only" or data.pipeline_version is not None:
        raise CsvProblem("reprocessing_unavailable")
    if job["kind"] == "documents":
        if job["state"] != "failed":
            raise CsvProblem("retry_not_eligible", 409)
        audit_job(db, job, "ingestion.manual_retry", user.id, request.state.request_id)
        db.execute(
            text("""UPDATE ingestion_jobs SET state='queued',attempt_in_cycle=0,
            ended_at=NULL,last_error_code=NULL,dispatch_at=now() WHERE id=:id"""),
            {"id": job_id},
        )
        db.execute(
            text("UPDATE documents SET status='queued' WHERE ingestion_job_id=:id"), {"id": job_id}
        )
        db.commit()
        dispatch(request, job_id)
        return accept(response, job_id, "queued")
    if job["kind"] not in {"reviews_csv", "tickets_csv"} or not (
        job["state"] == "failed" or (job["state"] == "partial" and job["rejected_count"] > 0)
    ):
        raise CsvProblem("retry_not_eligible", 409)
    # Preserve old counts in audit history while retrying only rejected and unfinished rows.
    audit_job(db, job, "ingestion.manual_retry", user.id, request.state.request_id)
    db.execute(
        text("""
        UPDATE ingestion_jobs SET state='queued',attempt_in_cycle=0,ended_at=NULL,
          last_error_code=NULL,dispatch_at=now() WHERE id=:id
    """),
        {"id": job_id},
    )
    db.execute(
        text("""
        DELETE FROM ingestion_job_records WHERE job_id=:id AND outcome='rejected'
    """),
        {"id": job_id},
    )
    refresh_counts(db, job_id)
    db.commit()
    dispatch(request, job_id)
    return accept(response, job_id, "queued")


@router.post("/tickets", status_code=201)
def create_ticket(
    request: Request,
    db: DB,
    user: Authenticated,
    data: TicketCreate,
    idempotency_key: HeaderKey = None,
) -> TicketView:
    if user.role not in {"support", "admin"}:
        raise HTTPException(403)
    if not data.ticket_text.strip() or "\0" in data.ticket_text:
        raise CsvProblem("invalid_text")
    external = (
        source_identifier(data.external_ticket_id, "invalid_source_id")
        if data.external_ticket_id is not None
        else None
    )
    if external is None and idempotency_key is None:
        raise CsvProblem("idempotency_key_required")
    result = insert_ticket(
        db,
        user.id,
        data.product_id,
        data.ticket_text,
        optional_text(data.mock_order_reference, "invalid_optional_field"),
        external,
        idempotency_key,
    )
    db.execute(
        text("""INSERT INTO audit_events(id,actor_id,event_type,entity_type,entity_id,request_id)
        VALUES (:id,:actor,'ticket_intake','ticket',:ticket,:request)"""),
        dict(id=uuid4(), actor=user.id, ticket=result["id"], request=request.state.request_id),
    )
    db.commit()
    return TicketView.model_validate(result)
