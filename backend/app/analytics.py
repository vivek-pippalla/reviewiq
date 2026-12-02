"""Fixed SQL catalog for the single-organization analyst boundary."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text

from app.enrichment_api import Pipeline
from app.routes import DB, Authenticated

router = APIRouter(prefix="/api/v1/analytics")
Catalog = Literal["overview", "aspects", "trends", "compare"]


class AnalyticsFilter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    pipeline_version: Pipeline
    product_ids: tuple[UUID, ...] = Field(default=(), max_length=2)
    date_from: datetime
    date_to: datetime
    aspect: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=200)
    mapping_version: str | None = Field(default=None, min_length=1, max_length=200)
    bucket: Literal["day", "month"] = "month"

    @model_validator(mode="after")
    def validate_filters(self) -> "AnalyticsFilter":
        if self.date_from.tzinfo is None or self.date_to.tzinfo is None:
            raise ValueError("Timezone required")
        if not timedelta(0) < self.date_to - self.date_from <= timedelta(days=366 * 5):
            raise ValueError("Require an increasing window of at most five years")
        if bool(self.category) != bool(self.mapping_version):
            raise ValueError("Category requires its mapping version")
        if len(set(self.product_ids)) != len(self.product_ids):
            raise ValueError("Duplicate product")
        return self


class Metric(BaseModel):
    model_config = ConfigDict(frozen=True)
    metric_id: str
    value: Decimal | None
    unit: Literal["reviews", "percent", "rating"]
    numerator: int | None = None
    denominator: int
    product_id: UUID | None = None
    aspect: str | None = None
    period: datetime | None = None
    status: Literal["available", "empty", "unavailable"]


class Metrics(BaseModel):
    model_config = ConfigDict(frozen=True)
    catalog: Catalog
    filters: AnalyticsFilter
    data_as_of: datetime
    query_version: str = "review-analytics-1"
    selection: str = "latest persisted result per review in the requested pipeline"
    window: str = "reviewed_at >= date_from AND reviewed_at < date_to; UTC buckets"
    rows: tuple[Metric, ...]


def require_analyst(user: Authenticated) -> None:
    if not user.is_active or user.role not in {"admin", "analyst"}:
        raise HTTPException(403)


# Identifiers and SQL fragments below are application constants. All input is bound.
COHORT = """WITH cohort AS (
 SELECT r.*,p.resolved_label,p.result_version FROM reviews r
 LEFT JOIN LATERAL (SELECT resolved_label,result_version FROM review_predictions
   WHERE review_id=r.id AND pipeline_version=:pipeline
   ORDER BY result_version DESC LIMIT 1) p ON true
 WHERE (cardinality(CAST(:products AS uuid[]))=0 OR r.product_id=ANY(CAST(:products AS uuid[])))
 AND r.reviewed_at>=:start AND r.reviewed_at<:end
), selected AS (
 SELECT c.* FROM cohort c WHERE
 (CAST(:aspect AS varchar) IS NULL AND CAST(:category AS varchar) IS NULL OR EXISTS (
 SELECT 1 FROM review_aspects a WHERE a.review_id=c.id
 AND a.pipeline_version=:pipeline AND a.result_version=c.result_version
 AND (CAST(:aspect AS varchar) IS NULL OR a.aspect_key=:aspect)
 AND (CAST(:category AS varchar) IS NULL OR
      (a.category_key=:category AND a.mapping_version=:mapping))))
)
"""
AGGREGATES = """count(id) total, count(resolved_label) known,
 count(*) FILTER (WHERE resolved_label='negative') negative,
 count(*) FILTER (WHERE resolved_label='positive') positive,
 count(*) FILTER (WHERE resolved_label='mixed') mixed, avg(rating) average_rating,
 100.0*count(*) FILTER (WHERE resolved_label='negative')/nullif(count(resolved_label),0) percentage,
 100.0*count(*) FILTER (WHERE resolved_label='positive')/nullif(count(resolved_label),0) positive_percentage,
 100.0*count(*) FILTER (WHERE resolved_label='mixed')/nullif(count(resolved_label),0) mixed_percentage"""
CATALOG = {
    "overview": COHORT + "SELECT " + AGGREGATES + " FROM selected",
    "compare": COHORT
    + "SELECT groups.product_id,"
    + AGGREGATES
    + " FROM unnest(CAST(:products AS uuid[])) groups(product_id) LEFT JOIN selected ON selected.product_id=groups.product_id GROUP BY groups.product_id ORDER BY groups.product_id",
    "trends": COHORT
    + "SELECT date_trunc(:bucket,reviewed_at AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' period,"
    + AGGREGATES
    + " FROM selected GROUP BY period ORDER BY period",
    "aspects": COHORT
    + """SELECT a.aspect_key, count(DISTINCT c.id) total,
      count(DISTINCT c.id) FILTER (WHERE a.sentiment='negative') negative,
      100.0*count(DISTINCT c.id) FILTER (WHERE a.sentiment='negative')/nullif(count(DISTINCT c.id),0) percentage
      FROM selected c JOIN review_aspects a ON a.review_id=c.id
      AND a.pipeline_version=:pipeline AND a.result_version=c.result_version
      WHERE (CAST(:aspect AS varchar) IS NULL OR a.aspect_key=:aspect)
      AND (CAST(:category AS varchar) IS NULL OR
        (a.category_key=:category AND a.mapping_version=:mapping))
      GROUP BY a.aspect_key ORDER BY a.aspect_key LIMIT 201""",
}


def metrics(db: DB, user: Authenticated, catalog: Catalog, filters: AnalyticsFilter) -> Metrics:
    require_analyst(user)
    if catalog not in CATALOG:
        raise HTTPException(422)
    if catalog == "compare" and len(filters.product_ids) != 2:
        raise HTTPException(422, detail="two_products_required")
    for identity in filters.product_ids:
        if (
            db.execute(text("SELECT id FROM products WHERE id=:id"), {"id": identity}).first()
            is None
        ):
            raise HTTPException(404)
    if (
        db.execute(
            text("SELECT 1 FROM review_predictions WHERE pipeline_version=:p LIMIT 1"),
            {"p": filters.pipeline_version},
        ).first()
        is None
    ):
        raise HTTPException(409, detail="pipeline_unavailable")
    params = dict(
        pipeline=filters.pipeline_version,
        products=list(filters.product_ids),
        start=filters.date_from,
        end=filters.date_to,
        aspect=filters.aspect,
        category=filters.category,
        mapping=filters.mapping_version,
        bucket=filters.bucket,
    )
    raw = list(db.execute(text(CATALOG[catalog]), params).mappings())
    if len(raw) > 200 and catalog == "aspects":
        raise HTTPException(422, detail="narrow_aspect_filters")
    result: list[Metric] = []
    for row in raw:
        total = int(row["total"])
        dimensions = dict(
            product_id=row.get("product_id"), aspect=row.get("aspect_key"), period=row.get("period")
        )
        known = total if catalog == "aspects" else int(row["known"])
        counts = {"total_reviews": total, "negative_reviews": int(row["negative"])}
        if catalog != "aspects":
            counts.update(
                known_reviews=known,
                unknown_reviews=total - known,
                positive_reviews=int(row["positive"]),
                mixed_reviews=int(row["mixed"]),
            )
        for name, value in counts.items():
            result.append(
                Metric(
                    metric_id=name,
                    value=Decimal(value),
                    unit="reviews",
                    denominator=total,
                    status="available" if total else "empty",
                    **dimensions,
                )
            )
        result.append(
            Metric(
                metric_id="negative_percentage",
                value=row["percentage"],
                numerator=int(row["negative"]),
                denominator=known,
                unit="percent",
                status="available" if known else "unavailable" if total else "empty",
                **dimensions,
            )
        )
        if catalog != "aspects":
            for label in ("positive", "mixed"):
                result.append(
                    Metric(
                        metric_id=label + "_percentage",
                        value=row[label + "_percentage"],
                        numerator=int(row[label]),
                        denominator=known,
                        unit="percent",
                        status="available" if known else "unavailable" if total else "empty",
                        **dimensions,
                    )
                )
            result.append(
                Metric(
                    metric_id="average_rating",
                    value=row["average_rating"],
                    denominator=total,
                    unit="rating",
                    status="available" if total else "empty",
                    **dimensions,
                )
            )
    return Metrics(
        catalog=catalog,
        filters=filters,
        data_as_of=db.execute(text("SELECT statement_timestamp()")).scalar_one(),
        rows=tuple(result),
    )


@router.get("/overview")
def overview(db: DB, user: Authenticated, filters: Annotated[AnalyticsFilter, Query()]) -> Metrics:
    return metrics(db, user, "overview", filters)


@router.get("/aspects")
def aspects(db: DB, user: Authenticated, filters: Annotated[AnalyticsFilter, Query()]) -> Metrics:
    return metrics(db, user, "aspects", filters)


@router.get("/trends")
def trends(db: DB, user: Authenticated, filters: Annotated[AnalyticsFilter, Query()]) -> Metrics:
    return metrics(db, user, "trends", filters)


@router.get("/compare")
def compare(db: DB, user: Authenticated, filters: Annotated[AnalyticsFilter, Query()]) -> Metrics:
    return metrics(db, user, "compare", filters)
