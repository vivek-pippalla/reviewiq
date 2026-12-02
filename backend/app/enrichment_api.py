"""Typed enrichment requests and stored-only review reads."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, JsonValue, model_validator
from sqlalchemy import text

from app.enrichment import request_enrichment
from app.ingestion_api import AcceptedJob, State, accept
from app.ingestion_csv import CsvProblem
from app.ingestion_repo import one
from app.routes import DB, Authenticated
from app.schemas import Input

router = APIRouter(prefix="/api/v1")
Pipeline = Annotated[
    str, Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
]


class EnrichRequest(Input):
    pipeline_version: Pipeline
    force_new_version: bool = False


class ReviewFilter(Input):
    query: str | None = Field(default=None, min_length=1, max_length=2000)
    aspect: str | None = Field(default=None, min_length=1, max_length=200)
    product_id: UUID | None = None
    sentiment: Literal["positive", "negative", "mixed"] | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    pipeline_version: Pipeline | None = None
    cursor: UUID | None = None
    limit: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def valid_dates(self) -> "ReviewFilter":
        for value in (self.date_from, self.date_to):
            if value is not None and value.tzinfo is None:
                raise ValueError("Timezone required")
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("Invalid date range")
        return self


class EvidenceView(BaseModel):
    ordinal: int
    raw_mention: str
    evidence_text: str
    span_start: int | None
    span_end: int | None
    polarity: Literal["positive", "negative", "neutral"]
    model_run_id: UUID


class AspectView(BaseModel):
    aspect_key: str
    sentiment: Literal["positive", "negative", "neutral", "mixed"]
    model_run_id: UUID
    evidence: list[EvidenceView]


class PredictionView(BaseModel):
    pipeline_version: str
    result_version: int
    status: Literal["succeeded", "unavailable"]
    native_label: Literal["positive", "negative"] | None
    model_score: float | None
    resolved_label: Literal["positive", "negative", "mixed"] | None
    bilstm_model_run_id: UUID | None
    absa_model_run_id: UUID | None
    provenance: dict[str, JsonValue]
    processed_at: datetime


class SummaryView(BaseModel):
    pipeline_version: str
    result_version: int
    summary_text: str
    status: Literal["succeeded", "passthrough", "unavailable", "failed"]
    model_run_id: UUID | None
    fallback_reason: str | None
    provenance: dict[str, JsonValue]


class ReviewView(BaseModel):
    id: UUID
    product_id: UUID
    raw_text: str
    source_system: str
    reviewed_at: datetime | None
    enrichment_status: State | None
    prediction: PredictionView | None
    summary: SummaryView | None
    aspects: list[AspectView]


class ReviewPage(BaseModel):
    items: list[ReviewView]
    next_cursor: UUID | None


@router.post("/reviews/{review_id}/enrich", status_code=202)
def enrich_review(
    request: Request,
    response: Response,
    db: DB,
    user: Authenticated,
    review_id: UUID,
    data: EnrichRequest,
) -> AcceptedJob:
    if user.role not in {"admin", "analyst"}:
        raise HTTPException(403)
    job = request_enrichment(
        db,
        review_id,
        data.pipeline_version,
        user.id,
        request.state.request_id,
        data.force_new_version,
    )
    db.commit()
    # Only the NLP-capable worker dispatches enrichment jobs during its existing maintenance loop.
    return accept(response, job["id"], job["state"])


@router.get("/reviews")
def list_reviews(
    db: DB, user: Authenticated, filters: Annotated[ReviewFilter, Query()]
) -> ReviewPage:
    if user.role not in {"admin", "analyst"}:
        raise HTTPException(403)
    if filters.cursor and one(db, "SELECT id FROM reviews WHERE id=:id", id=filters.cursor) is None:
        raise CsvProblem("invalid_cursor")
    rows = (
        db.execute(
            text("""SELECT r.*,j.state AS enrichment_status,j.pipeline_version,j.result_version
        FROM reviews r LEFT JOIN LATERAL (
            SELECT state,pipeline_version,result_version FROM ingestion_jobs WHERE review_id=r.id
            AND (CAST(:pipeline_version AS varchar) IS NULL OR pipeline_version=:pipeline_version)
            ORDER BY created_at DESC,id DESC LIMIT 1
        ) j ON true
        LEFT JOIN review_predictions p ON p.review_id=r.id AND p.pipeline_version=j.pipeline_version
            AND p.result_version=j.result_version
        WHERE (CAST(:product_id AS uuid) IS NULL OR r.product_id=:product_id)
            AND (CAST(:query AS varchar) IS NULL OR strpos(lower(r.raw_text),lower(:query))>0)
            AND (CAST(:aspect AS varchar) IS NULL OR EXISTS (
                SELECT 1 FROM review_aspects a WHERE a.review_id=r.id
                AND a.pipeline_version=j.pipeline_version AND a.result_version=j.result_version
                AND a.aspect_key=:aspect))
            AND (CAST(:sentiment AS varchar) IS NULL OR p.resolved_label=:sentiment)
            AND (CAST(:date_from AS timestamptz) IS NULL OR r.reviewed_at>=:date_from)
            AND (CAST(:date_to AS timestamptz) IS NULL OR r.reviewed_at<=:date_to)
            AND (CAST(:cursor AS uuid) IS NULL OR (r.created_at,r.id)<
                (SELECT created_at,id FROM reviews WHERE id=:cursor))
        ORDER BY r.created_at DESC,r.id DESC LIMIT :limit"""),
            dict(filters.model_dump(), limit=filters.limit + 1),
        )
        .mappings()
        .all()
    )
    items = []
    for row in rows[: filters.limit]:
        params = dict(r=row["id"], p=row["pipeline_version"], v=row["result_version"])
        where = " WHERE review_id=:r AND pipeline_version=:p AND result_version=:v"
        prediction = one(db, "SELECT * FROM review_predictions" + where, **params)
        summary = one(db, "SELECT * FROM review_summaries" + where, **params)
        aspects = []
        for aspect in db.execute(
            text("SELECT * FROM review_aspects" + where + " ORDER BY aspect_key"), params
        ).mappings():
            spans = (
                db.execute(
                    text(
                        "SELECT * FROM review_aspect_evidence WHERE review_aspect_id=:id ORDER BY ordinal"
                    ),
                    {"id": aspect["id"]},
                )
                .mappings()
                .all()
            )
            aspects.append(
                AspectView(**dict(aspect), evidence=[EvidenceView.model_validate(s) for s in spans])
            )
        items.append(
            ReviewView(
                **{
                    k: row[k]
                    for k in (
                        "id",
                        "product_id",
                        "raw_text",
                        "source_system",
                        "reviewed_at",
                        "enrichment_status",
                    )
                },
                prediction=PredictionView.model_validate(prediction) if prediction else None,
                summary=SummaryView.model_validate(summary) if summary else None,
                aspects=aspects,
            )
        )
    return ReviewPage(
        items=items,
        next_cursor=rows[filters.limit - 1]["id"] if len(rows) > filters.limit else None,
    )
