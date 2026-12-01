"""P5 document administration using existing authentication, storage and jobs."""

import hashlib
import json
from datetime import datetime
from pathlib import PurePath
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import text

from app.ingestion_api import dispatch
from app.ingestion_csv import MAX_BYTES, CsvProblem
from app.ingestion_repo import one
from app.ingestion_storage import store_upload
from app.routes import DB, Admin, Authenticated

router = APIRouter(prefix="/api/v1")
Category = Literal["manual", "policy", "warranty", "troubleshooting", "faq"]


@router.post("/documents", status_code=202)
async def upload_document(
    request: Request,
    db: DB,
    user: Admin,
    file: Annotated[UploadFile, File()],
    logical_document_key: Annotated[str, Form(min_length=1, max_length=128)],
    category: Annotated[Category, Form()],
    product_id: Annotated[UUID | None, Form()] = None,
    effective_at: Annotated[datetime | None, Form()] = None,
    expires_at: Annotated[datetime | None, Form()] = None,
) -> dict[str, object]:
    filename = file.filename or ""
    if not logical_document_key.strip() or "\0" in logical_document_key or "\0" in filename:
        raise CsvProblem("invalid_document_metadata")
    if len(filename) > 255 or PurePath(filename).suffix.lower() not in {".pdf", ".docx", ".txt"}:
        raise CsvProblem("unsupported_document_type", 415)
    if any(value is not None and value.tzinfo is None for value in (effective_at, expires_at)):
        raise CsvProblem("document_timezone_required")
    if effective_at and expires_at and expires_at <= effective_at:
        raise CsvProblem("invalid_document_dates")
    if product_id and one(db, "SELECT id FROM products WHERE id=:id", id=product_id) is None:
        raise HTTPException(404)
    data = await file.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise CsvProblem("document_size_invalid", 413)
    digest = hashlib.sha256(data).hexdigest()
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
        dict(key=logical_document_key),
    )
    prior = one(
        db,
        """SELECT * FROM documents WHERE logical_document_key=:key
        ORDER BY version DESC LIMIT 1""",
        key=logical_document_key,
    )
    if prior:
        if prior["product_id"] != product_id or prior["category"] != category:
            raise CsvProblem("document_scope_conflict", 409)
        if prior["sha256"] == digest:
            if prior["effective_at"] != effective_at or prior["expires_at"] != expires_at:
                raise CsvProblem("document_metadata_conflict", 409)
            return dict(id=prior["id"], job_id=prior["ingestion_job_id"], status=prior["status"])
        if prior["status"] not in {"ready", "failed"}:
            raise CsvProblem("document_version_pending", 409)
    identity, job_id = uuid4(), uuid4()
    key = store_upload(request.app.state.settings.upload_dir, identity, data)
    try:
        db.execute(
            text("""INSERT INTO ingestion_jobs
            (id,kind,source_system,file_hash,storage_key,requested_by,request_id,job_variant)
            VALUES (:id,'documents','document_upload',:hash,:key,:actor,:request,:variant)"""),
            dict(
                id=job_id,
                hash=digest,
                key=key,
                actor=user.id,
                request=request.state.request_id,
                variant=identity.hex,
            ),
        )
        db.execute(
            text("""INSERT INTO documents
            (id,logical_document_key,ingestion_job_id,product_id,category,filename,storage_key,
             sha256,version,uploaded_by,effective_at,expires_at)
            VALUES (:id,:logical,:job,:product,:category,:filename,:key,:hash,:version,:actor,:effective,:expires)"""),
            dict(
                id=identity,
                logical=logical_document_key,
                job=job_id,
                product=product_id,
                category=category,
                filename=filename,
                key=key,
                hash=digest,
                version=prior["version"] + 1 if prior else 1,
                actor=user.id,
                effective=effective_at,
                expires=expires_at,
            ),
        )
    except Exception:
        db.rollback()
        (request.app.state.settings.upload_dir / key).unlink(missing_ok=True)
        raise
    # Preserve the immutable upload if a commit has an ambiguous outcome.
    db.commit()
    dispatch(request, job_id)
    return dict(id=identity, job_id=job_id, status="queued")


@router.get("/documents")
def documents(
    db: DB,
    user: Authenticated,
    product_id: UUID | None = None,
    category: Category | None = None,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, object]:
    rows = (
        db.execute(
            text("""SELECT id,logical_document_key,version,product_id,category,
        filename,is_approved,status,effective_at,expires_at,page_count,retired_at
        FROM documents WHERE (:admin OR (is_approved AND status='ready' AND retired_at IS NULL
        AND (effective_at IS NULL OR effective_at<=now()) AND (expires_at IS NULL OR expires_at>now())))
        AND (CAST(:product AS uuid) IS NULL OR product_id=:product)
        AND (CAST(:category AS varchar) IS NULL OR category=:category)
        AND (CAST(:cursor AS uuid) IS NULL OR (created_at,id)<
          (SELECT created_at,id FROM documents WHERE id=:cursor))
        ORDER BY created_at DESC,id DESC LIMIT :limit"""),
            dict(
                admin=user.role == "admin",
                product=product_id,
                category=category,
                cursor=cursor,
                limit=limit + 1,
            ),
        )
        .mappings()
        .all()
    )
    return dict(
        items=[dict(row) for row in rows[:limit]],
        next_cursor=rows[limit - 1]["id"] if len(rows) > limit else None,
    )


@router.get("/documents/{identity}")
def document_detail(identity: UUID, db: DB, user: Authenticated) -> dict[str, object]:
    row = one(
        db,
        """SELECT id,logical_document_key,version,product_id,category,filename,
        is_approved,status,effective_at,expires_at,page_count,retired_at FROM documents
        WHERE id=:id AND (:admin OR (is_approved AND status='ready' AND retired_at IS NULL
        AND (effective_at IS NULL OR effective_at<=now()) AND (expires_at IS NULL OR expires_at>now())))""",
        id=identity,
        admin=user.role == "admin",
    )
    if row is None:
        raise HTTPException(404)
    return dict(row)


class Approval(BaseModel):
    approved: bool


@router.post("/documents/{identity}/approve")
def approve_document(
    identity: UUID, data: Approval, request: Request, db: DB, user: Admin
) -> dict[str, object]:
    row = one(db, "SELECT * FROM documents WHERE id=:id FOR UPDATE", id=identity)
    if row is None:
        raise HTTPException(404)
    if row["status"] != "ready" or row["retired_at"] is not None:
        raise CsvProblem("document_not_ready", 409)
    if row["is_approved"] != data.approved:
        db.execute(
            text("UPDATE documents SET is_approved=:approved WHERE id=:id"),
            dict(id=identity, approved=data.approved),
        )
        db.execute(
            text("""INSERT INTO audit_events
            (id,actor_id,event_type,entity_type,entity_id,request_id,previous_state,next_state)
            VALUES (:id,:actor,'document.approval','document',:doc,:request,
              CAST(:previous AS jsonb),CAST(:next AS jsonb))"""),
            dict(
                id=uuid4(),
                actor=user.id,
                doc=identity,
                request=request.state.request_id,
                previous=json.dumps(dict(approved=row["is_approved"])),
                next=json.dumps(dict(approved=data.approved)),
            ),
        )
    db.commit()
    return document_detail(identity, db, user)
