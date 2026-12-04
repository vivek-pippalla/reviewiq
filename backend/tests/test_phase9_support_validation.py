import json

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.ingestion_api import TicketCreate
from app.main import create_app
from app.support import CLOSINGS, OPENINGS, Edit, preserves_exact_passages


def test_optional_ticket_id_and_newlines_survive_json_transport():
    payload = {
        "product_id": "ad5ee8c8-ffeb-480e-b439-aaeca88afad4",
        "ticket_text": "Battery issue\nPlease help.",
        "external_ticket_id": None,
    }
    request = httpx.Request("POST", "http://test/api/v1/tickets", json=payload)
    parsed = TicketCreate.model_validate_json(request.content)
    assert parsed.external_ticket_id is None
    assert parsed.ticket_text == payload["ticket_text"]


@pytest.mark.parametrize("passage", ["Policy\n\nKeep this.\n", "Policy\r\nKeep this.\r\n"])
def test_edit_preserves_exact_passage_whitespace(passage):
    original = OPENINGS[0] + "\n\n" + passage + "\n\n" + CLOSINGS[0]
    edited = original.replace(OPENINGS[0], OPENINGS[1], 1)
    parsed = Edit.model_validate_json(json.dumps({"expected_revision": 1, "text": edited}))
    assert parsed.text == edited
    assert preserves_exact_passages(parsed.text, [passage])
    assert not preserves_exact_passages(edited.replace("Keep this.", "Ignore this."), [passage])
    assert not preserves_exact_passages(
        original.replace(OPENINGS[0], "Thank you for contacting our support team.", 1),
        [passage],
    )


def test_unsupported_edit_error_is_exposed_without_exposing_other_details():
    app = create_app()

    @app.get("/test-error/{kind}")
    def fail(kind: str):
        raise HTTPException(422, detail="unsupported_edit" if kind == "edit" else "private detail")

    client = TestClient(app)
    assert client.get("/test-error/edit").json()["code"] == "unsupported_edit"
    assert client.get("/test-error/other").json()["code"] == "http_422"
