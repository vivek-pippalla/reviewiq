"""Bounded review indexing and persisted, scoped vector/lexical evidence."""

import json
import math
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.analytics import COHORT, AnalyticsFilter, require_analyst
from app.document_chunks import chunk_document
from app.embeddings import VERSION, embed, validate_embedding
from app.routes import DB, Admin, Authenticated

router = APIRouter(prefix="/api/v1")
INDEX_VERSION = VERSION + ":page220-mean-l2-1"


class ReviewSearch(AnalyticsFilter):
    query: str = Field(min_length=1, max_length=2000)
    method: Literal["vector", "lexical", "union"] = "union"
    top_k: int = Field(default=5, ge=1, le=10)


def index_reviews(db: DB, limit: int = 20) -> int:
    """Worker command: bounded idempotent backfill; never truncate long reviews."""
    if not 1 <= limit <= 100:
        raise ValueError("index_batch_limit")
    rows = (
        db.execute(
            text("""SELECT r.id,r.raw_text FROM reviews r
        LEFT JOIN review_search_index i ON i.review_id=r.id
        WHERE i.review_id IS NULL OR i.embedding_model_version<>:version
        ORDER BY r.created_at,r.id LIMIT :limit"""),
            dict(version=INDEX_VERSION, limit=limit),
        )
        .mappings()
        .all()
    )
    for row in rows:
        chunks = chunk_document(row["id"], 1, "review", [(None, row["raw_text"])])
        vectors = []
        for offset in range(0, len(chunks), 32):
            vectors.extend(embed([c.content for c in chunks[offset : offset + 32]]))
        if not vectors:
            raise ValueError("empty_review_embedding")
        mean = [sum(v[i] for v in vectors) / len(vectors) for i in range(384)]
        norm = math.sqrt(sum(v * v for v in mean))
        vector = validate_embedding([v / norm for v in mean])
        db.execute(
            text("""INSERT INTO review_search_index
            (review_id,content,embedding,embedding_model_version)
            VALUES (:id,:content,CAST(:vector AS vector),:version)
            ON CONFLICT (review_id) DO UPDATE SET embedding=excluded.embedding,
            embedding_model_version=excluded.embedding_model_version,indexed_at=now()"""),
            dict(
                id=row["id"],
                content=row["raw_text"],
                vector=json.dumps(vector),
                version=INDEX_VERSION,
            ),
        )
    db.commit()
    return len(rows)


@router.post("/reviews/index", status_code=202)
def queue_review_index(request: Request, response: Response, db: DB, user: Admin) -> dict[str, Any]:
    """Queue one idempotent indexing pass; only one active pass can exist."""
    active = (
        db.execute(
            text(
                "SELECT id,state FROM ingestion_jobs WHERE kind='review_index' AND state IN ('queued','running','retry_wait')"
            )
        )
        .mappings()
        .first()
    )
    if active is not None:
        raise HTTPException(409, detail="review_index_already_active")
    available = db.execute(
        text("""
        SELECT EXISTS (SELECT 1 FROM reviews r LEFT JOIN review_search_index i ON i.review_id=r.id
          WHERE i.review_id IS NULL OR i.embedding_model_version<>:version)
    """),
        {"version": INDEX_VERSION},
    ).scalar_one()
    if not available:
        raise HTTPException(409, detail="reviews_already_indexed")
    job_id = uuid4()
    try:
        db.execute(
            text("""INSERT INTO ingestion_jobs
          (id,kind,source_system,requested_by,request_id,job_variant)
          VALUES (:id,'review_index','internal',:actor,:request,'batch_20')"""),
            {"id": job_id, "actor": user.id, "request": request.state.request_id},
        )
        db.execute(
            text("""INSERT INTO audit_events
          (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
          VALUES (:id,:actor,'review_index.queued','ingestion_job',:job,:request,CAST(:metadata AS jsonb))"""),
            {
                "id": uuid4(),
                "actor": user.id,
                "job": job_id,
                "request": request.state.request_id,
                "metadata": json.dumps({"batch_limit": 20}),
            },
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="review_index_already_active") from None
    config = request.app.state.settings
    from rq import Queue

    from app.ingestion_dispatch import reconcile

    reconcile(
        request.app.state.engine,
        Queue(config.queue_name, connection=request.app.state.login_redis),
        job_id=job_id,
        include_nlp=config.nlp_enabled,
    )
    response.headers["Location"] = f"/api/v1/jobs/{job_id}"
    return {"job_id": str(job_id), "state": "queued", "batch_limit": 20}


def run_index_job(job_id: str) -> None:
    """RQ task for the single bounded review-indexing pass."""
    import json

    from app.db import make_engine
    from app.settings import Settings

    config = Settings()
    engine = make_engine(config)
    identity = UUID(job_id)
    token = uuid4()
    try:
        with Session(engine) as db, db.begin():
            job = (
                db.execute(
                    text("""UPDATE ingestion_jobs SET state='running',attempt=attempt+1,
              attempt_in_cycle=attempt_in_cycle+1,lease_token=:token,
              lease_until=clock_timestamp()+180*interval '1 second',
              started_at=COALESCE(started_at,now()) WHERE id=:id AND kind='review_index'
              AND state='queued' AND attempt_in_cycle<3 RETURNING requested_by,request_id"""),
                    {"id": identity, "token": token},
                )
                .mappings()
                .first()
            )
            if job is None:
                return
            db.execute(
                text("""INSERT INTO audit_events
              (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
              VALUES (:id,:actor,'review_index.started','ingestion_job',:job,:request,'{}'::jsonb)"""),
                {
                    "id": uuid4(),
                    "actor": job["requested_by"],
                    "job": identity,
                    "request": job["request_id"],
                },
            )
        with Session(engine) as db:
            indexed = index_reviews(db, limit=20)
        with Session(engine) as db, db.begin():
            done = (
                db.execute(
                    text("""UPDATE ingestion_jobs SET state='succeeded',result_count=:count,
              input_count=:count,accepted_count=:count,duplicate_count=0,rejected_count=0,conflict_count=0,
              lease_token=NULL,lease_until=NULL,ended_at=now() WHERE id=:id AND kind='review_index'
              AND state='running' AND lease_token=:token RETURNING requested_by,request_id"""),
                    {"id": identity, "count": indexed, "token": token},
                )
                .mappings()
                .first()
            )
            if done:
                db.execute(
                    text("""INSERT INTO audit_events
                  (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
                  VALUES (:id,:actor,'review_index.succeeded','ingestion_job',:job,:request,CAST(:meta AS jsonb))"""),
                    {
                        "id": uuid4(),
                        "actor": done["requested_by"],
                        "job": identity,
                        "request": done["request_id"],
                        "meta": json.dumps({"indexed_count": indexed, "batch_limit": 20}),
                    },
                )
    except Exception:
        with Session(engine) as db, db.begin():
            job = (
                db.execute(
                    text("""UPDATE ingestion_jobs SET state='failed',last_error_code='review_index_failed',
              lease_token=NULL,lease_until=NULL,ended_at=now() WHERE id=:id AND kind='review_index'
              AND state='running' AND lease_token=:token RETURNING requested_by,request_id"""),
                    {"id": identity, "token": token},
                )
                .mappings()
                .first()
            )
            if job:
                db.execute(
                    text("""INSERT INTO audit_events
                  (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
                  VALUES (:id,:actor,'review_index.failed','ingestion_job',:job,:request,
                  '{"error_code":"review_index_failed"}'::jsonb)"""),
                    {
                        "id": uuid4(),
                        "actor": job["requested_by"],
                        "job": identity,
                        "request": job["request_id"],
                    },
                )
    finally:
        engine.dispose()


def retrieve_reviews(
    db: DB, user: Authenticated, request_id: str, data: ReviewSearch
) -> dict[str, Any]:
    require_analyst(user)
    args = dict(
        pipeline=data.pipeline_version,
        products=list(data.product_ids),
        start=data.date_from,
        end=data.date_to,
        aspect=data.aspect,
        category=data.category,
        mapping=data.mapping_version,
        query=data.query,
        version=INDEX_VERSION,
        k=data.top_k,
    )
    methods = ("vector", "lexical") if data.method == "union" else (data.method,)
    if "vector" in methods:
        try:
            args["vector"] = json.dumps(embed([data.query])[0])
        except ValueError:
            raise HTTPException(422, detail="query_token_limit") from None
        except Exception:
            raise HTTPException(503, detail="embedding_unavailable") from None
    hits: dict[str, dict[str, Any]] = {}
    base = (
        COHORT
        + """SELECT c.id,c.product_id,c.raw_text,c.result_version,
        i.indexed_at FROM selected c JOIN review_search_index i ON i.review_id=c.id
        WHERE i.embedding_model_version=:version """
    )
    for method in methods:
        suffix = (
            " ORDER BY i.embedding <=> CAST(:vector AS vector),c.id LIMIT :k"
            if method == "vector"
            else " AND i.fts @@ websearch_to_tsquery('english',:query) ORDER BY ts_rank_cd(i.fts,websearch_to_tsquery('english',:query)) DESC,c.id LIMIT :k"
        )
        rows = db.execute(text(base + suffix), args).mappings()
        for rank, row in enumerate(rows, 1):
            key = "review:" + str(row["id"])
            hit = hits.setdefault(
                key,
                dict(
                    citation_id=key,
                    source_type="review",
                    source_id=str(row["id"]),
                    product_id=str(row["product_id"]),
                    excerpt=row["raw_text"],
                    pipeline_version=data.pipeline_version,
                    result_version=row["result_version"],
                    retrieval_paths=[],
                    ranks={},
                ),
            )
            hit["retrieval_paths"].append(method)
            hit["ranks"][method] = rank
    identity = uuid4()
    ordered = list(hits.values())
    db.execute(
        text("""INSERT INTO retrieval_runs
        (id,request_id,requested_by,config_version,scope,status,hits)
        VALUES (:id,:request,:actor,:version,CAST(:scope AS jsonb),:status,CAST(:hits AS jsonb))"""),
        dict(
            id=identity,
            request=request_id,
            actor=user.id,
            version="review-union-1",
            scope=data.model_dump_json(),
            status="retrieved" if ordered else "empty",
            hits=json.dumps(ordered),
        ),
    )
    db.commit()
    return dict(
        retrieval_run_id=str(identity),
        hits=ordered,
        limitations=["Similarity and citation membership do not establish factual support."],
    )


@router.post("/reviews/search")
def search(data: ReviewSearch, request: Request, db: DB, user: Authenticated) -> dict[str, Any]:
    return retrieve_reviews(db, user, request.state.request_id, data)
