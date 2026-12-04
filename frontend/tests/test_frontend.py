from __future__ import annotations

import ast
from contextlib import nullcontext
from datetime import date
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[2]
from frontend.api_client import ApiClient, ApiError, ApiTransportError  # noqa: E402
from frontend.api_client.schemas import (  # noqa: E402
    CitationDTO,
    IntelligenceDTO,
    SupportActionDTO,
    current_revision,
)
from frontend.components.common import stable_idempotency_key  # noqa: E402
from frontend.components.metrics import metric_value  # noqa: E402
from frontend.navigation import PAGE_SPECS, page_titles_for_role  # noqa: E402
from frontend import session  # noqa: E402


def test_battery_question_shows_prerequisites_and_submits_selected_scope(monkeypatch):
    from unittest.mock import Mock
    from frontend.pages import intelligence

    product_id = str(uuid4())
    api = Mock()
    api.get.return_value = SimpleNamespace(
        items=[
            SimpleNamespace(
                name="Headphones", external_product_id="headphones-a", id=product_id
            )
        ]
    )
    api.post.return_value = None
    monkeypatch.setattr(intelligence, "client", lambda: nullcontext(api))
    app = AppTest.from_string(
        "from frontend.pages.intelligence import render\nrender()"
    ).run()
    assert "exact aspect key" in app.caption[0].value
    assert app.text_input[1].proto.placeholder == "battery_life"
    question = "Why do customers mention battery problems?"
    app.text_input[0].set_value(question)
    app.text_input[1].set_value("battery_life")
    app.multiselect[0].select(app.multiselect[0].options[0])
    app.date_input[0].set_value(date(2026, 1, 10))
    app.date_input[1].set_value(date(2026, 12, 5))
    app.button[0].click().run()
    assert not app.exception
    api.post.assert_called_once_with(
        "/api/v1/intelligence/ask",
        IntelligenceDTO,
        {
            "question": question,
            "aspect": "battery_life",
            "product_ids": [product_id],
            "pipeline_version": "overall-bilstm-absa-1",
            "bucket": "month",
            "date_from": "2026-01-10T00:00:00+00:00",
            "date_to": "2026-12-05T00:00:00+00:00",
        },
    )


def test_streamlit_login_screen_renders_without_api_side_effects() -> None:
    app = AppTest.from_file(str(ROOT / "frontend" / "app.py"))
    app.run()
    assert app.title[0].value == "ReviewIQ"
    assert app.text_input[0].label == "Email"
    assert app.text_input[1].proto.type == 1  # Streamlit TextInputType.PASSWORD.
    assert app.button[0].label == "Sign in"
    assert not app.exception


def test_role_navigation_is_explicit_and_limited() -> None:
    def titles(role: str) -> set[str]:
        return set(page_titles_for_role(role))

    for pages in PAGE_SPECS.values():
        paths = [path for _, _, path, _ in pages]
        assert len(paths) == len(set(paths))
    assert "Operations" in titles("admin")
    assert "Evaluation" not in titles("analyst")
    assert "Customer intelligence" in titles("analyst")
    assert "Support tickets" in titles("support")
    assert "Products & reviews" not in titles("support")
    assert titles("unknown") == set()


def test_sessions_are_isolated_and_clear_user_workflow_state(monkeypatch) -> None:
    first = {
        session.TOKEN_KEY: "private-token-a",
        "reviewiq_ticket_id": "ticket-a",
        session.API_URL_KEY: "http://api.local",
    }
    second = {session.TOKEN_KEY: "private-token-b"}
    monkeypatch.setattr(session, "st", SimpleNamespace(session_state=first))
    session.clear_session()
    assert session.TOKEN_KEY not in first
    assert "reviewiq_ticket_id" not in first
    assert first[session.API_URL_KEY] == "http://api.local"
    assert second[session.TOKEN_KEY] == "private-token-b"


def test_expired_token_clears_session_and_sets_visible_notice(monkeypatch) -> None:
    state = {
        session.TOKEN_KEY: "expired-token",
        session.EXPIRY_KEY: (datetime.now(UTC) - timedelta(seconds=1)).isoformat(),
        "reviewiq_review_search": {"sensitive": "old-user-state"},
    }
    monkeypatch.setattr(session, "st", SimpleNamespace(session_state=state))
    assert session.authenticated() is False
    assert session.TOKEN_KEY not in state
    assert "reviewiq_review_search" not in state
    assert state["reviewiq_expired_notice"] is True


@pytest.mark.parametrize("status", [401, 403, 409, 424, 503])
def test_http_failures_keep_status_and_safe_request_id(status: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status, json={"code": "safe_error", "request_id": "req-123"}
        )

    with ApiClient(
        "http://api.local",
        "never-return-token",
        http_transport=httpx.MockTransport(handler),
    ) as api:
        with pytest.raises(ApiError) as caught:
            api.raw_get("/api/v1/auth/me")
    assert caught.value.status_code == status
    assert caught.value.code == "safe_error"
    assert caught.value.request_id == "req-123"
    assert "never-return-token" not in str(caught.value)


def test_network_failure_is_sanitized() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("details contain private host", request=request)

    with ApiClient(
        "http://api.local", http_transport=httpx.MockTransport(handler)
    ) as api:
        with pytest.raises(ApiTransportError) as caught:
            api.raw_get("/health/live", authenticated=False)
    assert str(caught.value) == "FastAPI could not be reached."
    assert "private host" not in str(caught.value)


def test_http_timeout_covers_backend_grounded_generation_limit() -> None:
    with ApiClient("http://api.local") as api:
        assert api._http.timeout.read == 120.0


def test_none_query_parameters_are_omitted() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("limit") == "100"
        assert "cursor" not in request.url.params
        return httpx.Response(200, json={"items": [], "next_cursor": None})

    with ApiClient(
        "http://api.local", http_transport=httpx.MockTransport(handler)
    ) as api:
        response = api.raw_get("/api/v1/products", {"limit": 100, "cursor": None})
    assert response == {"items": [], "next_cursor": None}


def test_typed_metric_display_uses_sql_values_when_generated_prose_disagrees() -> None:
    response = IntelligenceDTO.model_validate(
        {
            "intent": "mixed",
            "status": "answered",
            "sql_metrics": {
                "catalog": "overview",
                "filters": {},
                "data_as_of": "2026-12-03T10:00:00Z",
                "query_version": "review-analytics-1",
                "selection": "latest persisted result per review",
                "window": "reviewed_at range",
                "rows": [
                    {
                        "metric_id": "negative_reviews",
                        "value": "0",
                        "unit": "reviews",
                        "numerator": 0,
                        "denominator": 2,
                        "status": "available",
                    },
                    {
                        "metric_id": "negative_percentage",
                        "value": None,
                        "unit": "percent",
                        "numerator": 0,
                        "denominator": 0,
                        "status": "unavailable",
                    },
                ],
            },
            "qualitative_text": "There were 99 negative reviews.",
        }
    )
    assert response.sql_metrics is not None
    counts = next(
        row for row in response.sql_metrics.rows if row.metric_id == "negative_reviews"
    )
    percent = next(
        row
        for row in response.sql_metrics.rows
        if row.metric_id == "negative_percentage"
    )
    assert metric_value(counts) == "0"
    assert metric_value(percent) == "N/A"
    assert response.qualitative_text != metric_value(counts)


def test_citation_contract_and_historical_draft_decisions() -> None:
    citation = CitationDTO.model_validate(
        {
            "citation_id": "doc:123:1:456",
            "source_type": "document",
            "page": 2,
            "excerpt": "Exact source passage.",
        }
    )
    assert citation.page == 2
    first = SupportActionDTO(id=uuid4(), revision=1, text="old", status="rejected")
    second = SupportActionDTO(
        id=uuid4(),
        revision=2,
        parent_action_id=first.id,
        text="new",
        status="awaiting_approval",
    )
    assert not current_revision("awaiting_approval", [first, second], first)
    assert current_revision("awaiting_approval", [first, second], second)
    assert not current_revision("rejected", [first], first)


def test_idempotency_keys_are_stable_for_reruns_and_separate_users() -> None:
    payload = {"ticket": "synthetic", "product": "headphones-a"}
    first = stable_idempotency_key("user-a", "ticket-create", payload)
    assert stable_idempotency_key("user-a", "ticket-create", payload) == first
    assert stable_idempotency_key("user-b", "ticket-create", payload) != first
    assert (
        stable_idempotency_key(
            "user-a", "ticket-create", {**payload, "ticket": "other"}
        )
        != first
    )


def test_frontend_source_has_no_direct_data_or_model_access() -> None:
    forbidden = {"sqlalchemy", "psycopg", "redis", "app", "tensorflow", "torch"}
    for path in ROOT.joinpath("frontend").rglob("*.py"):
        if "tests" in path.parts or ".venv" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name.split(".", maxsplit=1)[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [(node.module or "").split(".", maxsplit=1)[0]]
            else:
                continue
            assert not forbidden.intersection(modules), f"Forbidden import in {path}"
