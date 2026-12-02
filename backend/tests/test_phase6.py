from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.analytics import AnalyticsFilter, Metric, Metrics, require_analyst
from app.intelligence import ask, render, route
from app.knowledge import validate_answer


def filters():
    return AnalyticsFilter(
        pipeline_version="p6-test",
        date_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        date_to=datetime(2026, 2, 1, tzinfo=timezone.utc),
    )


@pytest.mark.parametrize(
    "question,intent,catalog",
    [
        ("How many reviews?", "sql", "overview"),
        ("What percent are negative?", "sql", "overview"),
        ("Review trends", "sql", "trends"),
        ("Aspect metrics", "sql", "aspects"),
        ("Compare products and explain why", "mixed", "compare"),
        ("Why do customers dislike battery life?", "retrieval", None),
        ("How much money was lost?", "unsupported", None),
        ("SELECT * FROM users", "unsupported", None),
        ("How many reviews; DROP TABLE reviews", "unsupported", None),
    ],
)
def test_routing(question, intent, catalog):
    assert route(question) == (intent, catalog)


@pytest.mark.parametrize("role,active", [("support", True), ("analyst", False), ("unknown", True)])
def test_role_scope(role, active):
    with pytest.raises(HTTPException) as error:
        require_analyst(SimpleNamespace(role=role, is_active=active))
    assert error.value.status_code == 403


def test_filters_and_deep_immutability():
    f = filters()
    for patch in (
        {"category": "battery"},
        {"date_to": f.date_from},
        {"date_from": datetime(2026, 1, 1)},
        {"product_ids": [uuid4()] * 3},
    ):
        with pytest.raises(ValidationError):
            AnalyticsFilter(**(f.model_dump() | patch))
    metric = Metric(
        metric_id="negative_percentage",
        value=Decimal(50),
        unit="percent",
        numerator=1,
        denominator=2,
        status="available",
    )
    result = Metrics(catalog="overview", filters=f, data_as_of=f.date_to, rows=(metric,))
    with pytest.raises(ValidationError):
        metric.value = Decimal(99)
    with pytest.raises(ValidationError):
        f.pipeline_version = "different"
    assert render(result) == ("negative_percentage: 50 percent (denominator 2)",)


def test_citation_membership():
    hit = dict(citation_id="review:allowed", source_id="allowed", excerpt="battery fails")
    with pytest.raises(ValueError):
        validate_answer(
            dict(status="answered", answer="claim", citations=["review:private"]), [hit]
        )
    assert validate_answer(
        dict(status="answered", answer="claim", citations=["review:allowed"]), [hit]
    )["citations"] == [hit]


def test_sql_only_does_not_call_provider(monkeypatch):
    from app.intelligence import Question

    f = filters()
    result = Metrics(catalog="overview", filters=f, data_as_of=f.date_to, rows=())
    monkeypatch.setattr("app.intelligence.metrics", lambda *args: result)
    provider = Mock(side_effect=AssertionError("provider must not run"))
    monkeypatch.setattr("app.intelligence.explain", provider)
    response = ask(
        Question(**f.model_dump(), question="How many reviews?"),
        Mock(),
        Mock(),
        SimpleNamespace(role="analyst", is_active=True),
    )
    assert response["sql_metrics"] is result
    provider.assert_not_called()


@pytest.mark.parametrize("outcome", ["incorrect", "offline"])
def test_mixed_numbers_remain_sql_owned(monkeypatch, outcome):
    from app.intelligence import Question

    f = filters()
    row = Metric(
        metric_id="total_reviews",
        value=Decimal(3),
        unit="reviews",
        denominator=3,
        status="available",
    )
    result = Metrics(catalog="overview", filters=f, data_as_of=f.date_to, rows=(row,))
    hit = dict(citation_id="review:allowed", excerpt="battery fails")
    monkeypatch.setattr("app.intelligence.metrics", lambda *args: result)
    monkeypatch.setattr(
        "app.intelligence.retrieve_reviews",
        lambda *args: dict(retrieval_run_id="persisted", hits=[hit]),
    )
    monkeypatch.setattr(
        "app.intelligence.prepare",
        lambda *args: [dict(hit=hit, label="negative", quote=hit["excerpt"])],
    )
    provider = (
        Mock(side_effect=OSError("offline"))
        if outcome == "offline"
        else Mock(
            return_value=dict(status="answered", answer="There are 999 reviews", citations=[hit])
        )
    )
    monkeypatch.setattr("app.intelligence.explain", provider)
    response = ask(
        Question(**f.model_dump(), question="How many reviews and explain why"),
        Mock(),
        Mock(),
        SimpleNamespace(role="analyst", is_active=True, id=uuid4()),
    )
    assert response["sql_metrics"] is result
    assert response["numeric_text"] == ("total_reviews: 3 reviews (denominator 3)",)
    assert response["retrieval_run_id"] == "persisted"
    if outcome == "offline":
        assert response["status"] == "generation_unavailable"
        assert response["extractive_evidence"][0]["excerpt"] == hit["excerpt"]


def test_unsupported_does_not_access_database():
    from app.intelligence import Question

    db = Mock()
    response = ask(
        Question(**filters().model_dump(), question="Revenue?"),
        Mock(),
        db,
        SimpleNamespace(role="analyst", is_active=True),
    )
    assert response["status"] == "unsupported"
    db.execute.assert_not_called()


def test_review_search_filters_are_bound_and_role_guarded():
    from app.enrichment_api import ReviewFilter, list_reviews

    db = Mock()
    db.execute.return_value.mappings.return_value.all.return_value = []
    injected = "battery'; DROP TABLE reviews; --"
    product = uuid4()
    result = list_reviews(
        db,
        SimpleNamespace(role="analyst"),
        ReviewFilter(query=injected, aspect=injected, product_id=product, limit=2),
    )
    assert result.items == [] and result.next_cursor is None
    statement, params = db.execute.call_args.args
    assert injected not in str(statement)
    assert params["query"] == injected and params["aspect"] == injected
    assert params["product_id"] == product and params["limit"] == 3
    assert "ORDER BY r.created_at DESC,r.id DESC" in str(statement)
    db.reset_mock()
    with pytest.raises(HTTPException):
        list_reviews(db, SimpleNamespace(role="support"), ReviewFilter())
    db.execute.assert_not_called()


def test_missing_evidence_abstains_without_generation(monkeypatch):
    from app.intelligence import Question

    monkeypatch.setattr(
        "app.intelligence.retrieve_reviews",
        lambda *args: dict(retrieval_run_id="empty-run", hits=[]),
    )
    provider = Mock(side_effect=AssertionError("must not generate"))
    monkeypatch.setattr("app.intelligence.explain", provider)
    result = ask(
        Question(**filters().model_dump(), question="Why do customers complain?"),
        Mock(),
        Mock(),
        SimpleNamespace(role="analyst", is_active=True),
    )
    assert result["status"] == "insufficient_evidence"
    assert result["retrieval_run_id"] == "empty-run"
    provider.assert_not_called()
