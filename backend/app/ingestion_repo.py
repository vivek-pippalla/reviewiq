import hashlib
import json
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from app.ingestion_csv import CSV_KINDS, CsvProblem, SourceRow

Outcome = tuple[str, UUID | None, str | None]


def one(db: Session, query: str, **values: Any) -> RowMapping | None:
    return db.execute(text(query), values).mappings().first()


def upload_job(
    db: Session,
    kind: str,
    source: str,
    digest: str,
    upload_id: UUID,
    key: str,
    count: int,
    actor: UUID,
    request_id: str,
    request_key: str | None,
    is_admin: bool,
) -> RowMapping:
    values = dict(
        id=upload_id,
        kind=kind,
        source=source,
        digest=digest,
        key=key,
        count=count,
        actor=actor,
        request_id=request_id,
    )
    job = one(
        db,
        """
        INSERT INTO ingestion_jobs (id,kind,source_system,file_hash,storage_key,input_count,
          requested_by,request_id,accepted_count,rejected_count,duplicate_count,conflict_count)
        VALUES (:id,:kind,:source,:digest,:key,:count,:actor,:request_id,0,0,0,0)
        ON CONFLICT (kind,source_system,file_hash,job_variant) DO NOTHING RETURNING *
    """,
        **values,
    )
    if job is None:
        job = one(
            db,
            """
            SELECT * FROM ingestion_jobs WHERE kind=:kind AND source_system=:source
              AND file_hash=:digest AND job_variant='initial'
        """,
            kind=kind,
            source=source,
            digest=digest,
        )
        if job is None or (job["requested_by"] != actor and not is_admin):
            raise CsvProblem("upload_conflict", 409)
    if request_key:
        binding = one(
            db,
            """
            INSERT INTO ingestion_request_keys (requested_by,kind,request_key,job_id)
            VALUES (:actor,:kind,:request_key,:job)
            ON CONFLICT DO NOTHING RETURNING job_id
        """,
            actor=actor,
            kind=kind,
            request_key=request_key,
            job=job["id"],
        )
        if binding is None:
            binding = one(
                db,
                """
                SELECT job_id FROM ingestion_request_keys WHERE requested_by=:actor
                  AND kind=:kind AND request_key=:request_key
            """,
                actor=actor,
                kind=kind,
                request_key=request_key,
            )
        if binding is None or binding["job_id"] != job["id"]:
            raise CsvProblem("idempotency_conflict", 409)
    return job


def audit_job(
    db: Session,
    job: RowMapping,
    event: str,
    actor: UUID | None = None,
    request_id: str | None = None,
) -> None:
    metadata = json.dumps(
        {
            k: job[k]
            for k in (
                "attempt",
                "last_error_code",
                "accepted_count",
                "rejected_count",
                "duplicate_count",
                "conflict_count",
            )
        }
    )
    db.execute(
        text("""
        INSERT INTO audit_events(id, actor_id, event_type, entity_type, entity_id, request_id,
          metadata_json)
        VALUES (:id,:actor,:event,'ingestion_job',:job,:request_id,CAST(:meta AS jsonb))
    """),
        dict(
            id=uuid4(),
            actor=actor or job["requested_by"],
            event=event,
            job=job["id"],
            request_id=request_id or job["request_id"],
            meta=metadata,
        ),
    )


def source_hash(row: SourceRow, product: UUID) -> str:
    canonical = (
        str(product),
        row.raw_text,
        row.rating,
        row.timestamp.isoformat() if row.timestamp else None,
        row.detail,
    )
    return hashlib.sha256(json.dumps(canonical).encode()).hexdigest()


def persist_row(db: Session, job: RowMapping, row: SourceRow) -> Outcome:
    product = one(
        db, "SELECT id FROM products WHERE external_product_id=:ext", ext=row.product_external_id
    )
    if product is None:
        return "rejected", None, "unknown_product"
    params = dict(
        id=uuid4(),
        source=job["source_system"],
        ext=row.source_id,
        product=product["id"],
        raw=row.raw_text,
        rating=row.rating,
        date=row.timestamp,
        detail=row.detail,
        job=job["id"],
        actor=job["requested_by"],
        raw_hash=hashlib.sha256(row.raw_text.encode()).hexdigest(),
        digest=source_hash(row, product["id"]),
    )
    if job["kind"] == CSV_KINDS[0]:
        insert = """
            INSERT INTO reviews (id,source_system,external_review_id,product_id,raw_text,
                rating,reviewed_at,source_label,ingestion_job_id,raw_hash,content_hash)
            VALUES (:id,:source,:ext,:product,:raw,:rating,:date,:detail,:job,:raw_hash,:digest)
            ON CONFLICT (source_system,external_review_id) DO NOTHING RETURNING id
        """
        lookup = """
            SELECT id, content_hash FROM reviews WHERE source_system=:source AND external_review_id=:ext
        """
    else:
        insert = """
            INSERT INTO support_tickets (id,source_system,external_ticket_id,product_id,raw_text,
                source_created_at,order_reference,ingestion_job_id,created_by,raw_hash,content_hash)
            VALUES (:id,:source,:ext,:product,:raw,:date,:detail,:job,:actor,:raw_hash,:digest)
            ON CONFLICT (source_system,external_ticket_id) DO NOTHING RETURNING id
        """
        lookup = """
            SELECT id, content_hash FROM support_tickets
            WHERE source_system=:source AND external_ticket_id=:ext
        """
    created = one(db, insert, **params)
    if created is not None:
        return "accepted", created["id"], None
    prior = one(db, lookup, source=job["source_system"], ext=row.source_id)
    if prior is None:
        raise RuntimeError("Source identity disappeared")
    if prior["content_hash"] == params["digest"]:
        return "duplicate", prior["id"], None
    return "conflict", prior["id"], "source_conflict"


def insert_ticket(
    db: Session,
    actor: UUID,
    product_id: UUID,
    raw: str,
    order: str | None,
    external_id: str | None,
    key: str | None,
) -> RowMapping:
    if one(db, "SELECT id FROM products WHERE id=:id", id=product_id) is None:
        raise CsvProblem("product_not_found", 404)
    digest = source_hash(SourceRow("", "", raw, None, detail=order), product_id)
    created = one(
        db,
        """
        INSERT INTO support_tickets(id,source_system,external_ticket_id,api_idempotency_key,
          product_id,raw_text,order_reference,raw_hash,content_hash,created_by)
        VALUES (:id,'api',:ext,:key,:product,:raw,:detail,:raw_hash,:digest,:actor)
        ON CONFLICT DO NOTHING RETURNING *
    """,
        id=uuid4(),
        ext=external_id,
        key=key,
        product=product_id,
        raw=raw,
        detail=order,
        raw_hash=hashlib.sha256(raw.encode()).hexdigest(),
        digest=digest,
        actor=actor,
    )
    if created is not None:
        return created
    prior = one(
        db,
        """
        SELECT * FROM support_tickets WHERE source_system='api' AND created_by=:actor
          AND ((:ext IS NOT NULL AND external_ticket_id=:ext)
            OR (:key IS NOT NULL AND api_idempotency_key=:key))
    """.replace(":ext IS", "CAST(:ext AS varchar) IS").replace(
            ":key IS", "CAST(:key AS varchar) IS"
        ),
        actor=actor,
        ext=external_id,
        key=key,
    )
    if (
        prior is None
        or prior["content_hash"] != digest
        or prior["external_ticket_id"] != external_id
        or (key is not None and prior["api_idempotency_key"] != key)
    ):
        raise CsvProblem("ticket_conflict", 409)
    return prior
