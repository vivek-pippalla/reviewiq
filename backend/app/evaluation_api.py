"""Authenticated API for queued evaluation runs and basic monitoring."""

import json
import logging
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from rq import Queue
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.evaluation import (
    SUITE_NAME,
    failure_demo_descriptor,
    prompt_hashes,
    suite_descriptor,
)
from app.ingestion_dispatch import reconcile
from app.models import User
from app.routes import DB, Admin, Authenticated
from app.schemas import Input

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/evaluations")
monitoring_router = APIRouter(prefix="/api/v1/monitoring")


class EvaluationSubmit(Input):
    suite_name: str = Field(min_length=1, max_length=100)


class EvaluationAccepted(BaseModel):
    evaluation_run_id: UUID
    job_id: UUID
    state: str


class EvaluationRunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID
    suite_name: str
    suite_version: str
    state: str
    dataset_hash: str
    config_hash: str
    model_hash: str
    prompt_hashes: dict[str, str]
    metrics: dict[str, Any] | None
    case_count: int | None
    passed_count: int | None
    failed_count: int | None
    environment: dict[str, Any] | None
    error_code: str | None
    requested_by: UUID
    request_id: str
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None


class EvaluationRunPage(BaseModel):
    items: list[EvaluationRunView]
    next_cursor: UUID | None


def validate_evaluation_job(db: DB, job_id: UUID) -> None:
    """Reject a link to an existing non-evaluation shared-ledger job."""
    kind = db.execute(
        text("SELECT kind FROM ingestion_jobs WHERE id=:id"), {"id": job_id}
    ).scalar_one_or_none()
    if kind != "evaluation":
        raise ValueError("evaluation_job_kind_required")


def _audit_queued(
    db: DB,
    run_id: UUID,
    job_id: UUID,
    user: User,
    request_id: str,
    suite_name: str = SUITE_NAME,
) -> None:
    db.execute(
        text("""INSERT INTO audit_events
          (id,actor_id,event_type,entity_type,entity_id,request_id,metadata_json)
          VALUES (:id,:actor,'evaluation.queued','evaluation_run',:run,:request,CAST(:metadata AS jsonb))"""),
        {
            "id": uuid4(),
            "actor": user.id,
            "run": run_id,
            "request": request_id,
            "metadata": json.dumps({"job_id": str(job_id), "suite": suite_name}),
        },
    )


@router.post("/runs", status_code=202, response_model=EvaluationAccepted)
def submit_evaluation(
    request: Request,
    response: Response,
    db: DB,
    user: Admin,
    data: EvaluationSubmit,
) -> EvaluationAccepted:
    if data.suite_name != SUITE_NAME:
        raise HTTPException(404, detail="evaluation_suite_not_found")
    try:
        descriptor = suite_descriptor()
    except ValueError:
        raise HTTPException(503, detail="evaluation_suite_unavailable") from None

    job_id, run_id = uuid4(), uuid4()
    try:
        db.execute(
            text("""INSERT INTO ingestion_jobs
              (id,kind,source_system,requested_by,request_id,job_variant)
              VALUES (:id,'evaluation','internal',:actor,:request,'initial')"""),
            {"id": job_id, "actor": user.id, "request": request.state.request_id},
        )
        validate_evaluation_job(db, job_id)
        db.execute(
            text("""INSERT INTO evaluation_runs
              (id,job_id,job_kind,suite_name,suite_version,dataset_hash,config_hash,model_hash,
               prompt_hashes,state,requested_by,request_id)
              VALUES (:id,:job,'evaluation',:suite,:version,:dataset,:config,:model,
               CAST(:prompts AS jsonb),'queued',:actor,:request)"""),
            {
                "id": run_id,
                "job": job_id,
                "suite": descriptor["suite_name"],
                "version": descriptor["suite_version"],
                "dataset": descriptor["dataset_hash"],
                "config": descriptor["config_hash"],
                "model": descriptor["model_hash"],
                "prompts": json.dumps(prompt_hashes(), sort_keys=True),
                "actor": user.id,
                "request": request.state.request_id,
            },
        )
        _audit_queued(
            db,
            run_id,
            job_id,
            user,
            request.state.request_id,
            suite_name=descriptor["suite_name"],
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="evaluation_already_active") from None
    except ValueError:
        db.rollback()
        raise HTTPException(409, detail="evaluation_job_kind_required") from None

    config = request.app.state.settings
    queue = Queue(config.queue_name, connection=request.app.state.login_redis)
    reconcile(request.app.state.engine, queue, job_id=job_id, include_nlp=config.nlp_enabled)
    response.headers["Location"] = f"/api/v1/evaluations/runs/{run_id}"
    logger.info(
        "%s",
        json.dumps(
            {
                "event": "evaluation_queued",
                "request_id": request.state.request_id,
                "evaluation_run_id": str(run_id),
                "job_id": str(job_id),
                "suite": SUITE_NAME,
            },
            sort_keys=True,
        ),
    )
    return EvaluationAccepted(evaluation_run_id=run_id, job_id=job_id, state="queued")


@router.post("/demonstrations/failure", status_code=202, response_model=EvaluationAccepted)
def submit_failure_demonstration(
    request: Request, response: Response, db: DB, user: Admin
) -> EvaluationAccepted:
    """Queue only the fixed repository fixture that demonstrates a failed check."""
    descriptor = failure_demo_descriptor()
    job_id, run_id = uuid4(), uuid4()
    try:
        db.execute(
            text("""INSERT INTO ingestion_jobs
          (id,kind,source_system,requested_by,request_id,job_variant)
          VALUES (:id,'evaluation','internal',:actor,:request,'failure_demo_v1')"""),
            {"id": job_id, "actor": user.id, "request": request.state.request_id},
        )
        db.execute(
            text("""INSERT INTO evaluation_runs
          (id,job_id,job_kind,suite_name,suite_version,dataset_hash,config_hash,model_hash,
           prompt_hashes,state,requested_by,request_id)
          VALUES (:id,:job,'evaluation',:suite,:version,:dataset,:config,:model,
           CAST(:prompts AS jsonb),'queued',:actor,:request)"""),
            {
                "id": run_id,
                "job": job_id,
                "suite": descriptor["suite_name"],
                "version": descriptor["suite_version"],
                "dataset": descriptor["dataset_hash"],
                "config": descriptor["config_hash"],
                "model": descriptor["model_hash"],
                "prompts": json.dumps(prompt_hashes(), sort_keys=True),
                "actor": user.id,
                "request": request.state.request_id,
            },
        )
        _audit_queued(
            db,
            run_id,
            job_id,
            user,
            request.state.request_id,
            suite_name=descriptor["suite_name"],
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="evaluation_demonstration_already_active") from None
    config = request.app.state.settings
    reconcile(
        request.app.state.engine,
        Queue(config.queue_name, connection=request.app.state.login_redis),
        job_id=job_id,
        include_nlp=config.nlp_enabled,
    )
    response.headers["Location"] = f"/api/v1/evaluations/runs/{run_id}"
    return EvaluationAccepted(evaluation_run_id=run_id, job_id=job_id, state="queued")


@router.get("/runs", response_model=EvaluationRunPage)
def list_evaluation_runs(
    db: DB,
    user: Admin,
    cursor: UUID | None = None,
    limit: int = Query(20, ge=1, le=100),
) -> EvaluationRunPage:
    if (
        cursor is not None
        and db.execute(text("SELECT id FROM evaluation_runs WHERE id=:id"), {"id": cursor}).first()
        is None
    ):
        raise HTTPException(422, detail="invalid_cursor")
    rows = (
        db.execute(
            text("""SELECT * FROM evaluation_runs
              WHERE CAST(:cursor AS uuid) IS NULL OR (created_at,id) <
                (SELECT created_at,id FROM evaluation_runs WHERE id=:cursor)
              ORDER BY created_at DESC,id DESC LIMIT :limit"""),
            {"cursor": cursor, "limit": limit + 1},
        )
        .mappings()
        .all()
    )
    items = [EvaluationRunView.model_validate(row) for row in rows[:limit]]
    return EvaluationRunPage(
        items=items,
        next_cursor=items[-1].id if len(rows) > limit and items else None,
    )


@router.get("/runs/{run_id}", response_model=EvaluationRunView)
def get_evaluation_run(db: DB, user: Admin, run_id: UUID) -> EvaluationRunView:
    row = (
        db.execute(text("SELECT * FROM evaluation_runs WHERE id=:id"), {"id": run_id})
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(404, detail="evaluation_run_not_found")
    return EvaluationRunView.model_validate(row)


@monitoring_router.get("/summary")
def monitoring_summary(db: DB, user: Authenticated) -> dict[str, Any]:
    if user.role != "admin":
        raise HTTPException(403)
    jobs = db.execute(
        text("""SELECT state,count(*) AS count FROM ingestion_jobs
          WHERE created_at >= now() - interval '24 hours' GROUP BY state ORDER BY state""")
    ).mappings()
    evaluations = db.execute(
        text("""SELECT state,count(*) AS count FROM evaluation_runs
          WHERE created_at >= now() - interval '24 hours' GROUP BY state ORDER BY state""")
    ).mappings()
    calls = (
        db.execute(
            text("""SELECT count(*) AS call_count,
          percentile_cont(0.50) WITHIN GROUP (ORDER BY latency_ms) AS p50_latency_ms,
          percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms,
          count(*) FILTER (WHERE status IN ('failed','timeout')) AS failed_calls,
          sum(input_tokens) AS provider_input_tokens,sum(output_tokens) AS provider_output_tokens
          FROM model_runs WHERE run_granularity='llm_call'
            AND started_at >= now() - interval '24 hours'""")
        )
        .mappings()
        .one()
    )
    return {
        "window": "last_24_hours",
        "job_counts_by_state": {row["state"]: int(row["count"]) for row in jobs},
        "evaluation_counts_by_state": {row["state"]: int(row["count"]) for row in evaluations},
        "llm_calls": dict(calls),
        "latency_unit": "milliseconds measured locally at provider call sites",
        "token_source": "provider-reported usage; NULL usage is excluded from sums",
    }
