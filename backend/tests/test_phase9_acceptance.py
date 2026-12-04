from frontend.api_client.schemas import DecisionDTO
from sqlalchemy import text
from test_phase7 import context, live_config, make_draft, new_ticket, workflow  # noqa: F401


def test_approval_response_and_idempotent_replay(workflow):  # noqa: F811
    client, engine, _, _, admin, reader = workflow
    ticket_id, version = new_ticket(workflow)
    draft = make_draft(workflow, ticket_id, version)
    path = f"/api/v1/tickets/{ticket_id}/drafts/{draft['id']}/decision"
    body = dict(expected_revision=1, decision="approve")
    headers = {**admin, "Idempotency-Key": "phase9-decision-replay"}
    first = client.post(path, headers=headers, json=body)
    assert first.status_code == 200
    DecisionDTO.model_validate(first.json())
    replay = client.post(path, headers=headers, json=body)
    assert replay.status_code == 200 and replay.json() == first.json()
    assert client.post(path, headers=reader, json=body).status_code == 403
    assert client.post(path, headers=admin, json=body).status_code == 409
    with engine.connect() as db:
        assert (
            db.scalar(
                text("SELECT count(*) FROM approvals WHERE action_id=:id"), {"id": draft["id"]}
            )
            == 1
        )
        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM audit_events WHERE entity_id=:id "
                    "AND event_type='support_approved'"
                ),
                {"id": ticket_id},
            )
            == 1
        )


def test_blank_optional_ticket_id_once_with_current_payload(context):  # noqa: F811
    client, engine, product, _, admin, reader = context
    body = dict(
        product_id=str(product),
        ticket_text="Phase 9 blank optional ID check",
        external_ticket_id="".strip() or None,
    )
    headers = {**admin, "Idempotency-Key": "phase9-blank-ticket"}
    first = client.post("/api/v1/tickets", headers=headers, json=body)
    assert first.status_code == 201, first.text
    assert first.json()["external_ticket_id"] is None
    replay = client.post("/api/v1/tickets", headers=headers, json=body)
    assert replay.json()["id"] == first.json()["id"]
    assert client.post("/api/v1/tickets", headers=reader, json=body).status_code == 403
    with engine.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM support_tickets")) == 1
