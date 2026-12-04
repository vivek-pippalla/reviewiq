import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_phase2 import live_config  # noqa: F401
from test_phase5_integration import context  # noqa: F401

from app import support
from app.document_work import run_document


def test_edit_preserves_exact_passages_with_boundary_newlines():
    passages = ["First exact source passage.\n", "\nSecond exact source passage.\n"]
    evidence = "\n\n".join(passages)
    draft = f"{support.OPENINGS[0]}\n\n{evidence}\n\n{support.CLOSINGS[0]}"

    assert support.preserves_exact_passages(draft, passages)
    reordered = f"{support.OPENINGS[1]}\n\n{passages[1]}\n\n{passages[0]}\n\n{support.CLOSINGS[1]}"
    assert support.preserves_exact_passages(reordered, passages)
    assert not support.preserves_exact_passages(draft.replace("First", "Changed"), passages)


@pytest.fixture
def workflow(context, monkeypatch):  # noqa: F811
    client, engine, product, other, admin, reader = context
    if os.environ.get("REVIEWIQ_P7_LIVE"):
        from app.embeddings import embed

        monkeypatch.setattr("app.document_work.embed", embed)
        monkeypatch.setattr("app.knowledge.embed", embed)
    for category, body in [
        ("troubleshooting", "For battery drain, fully charge the headphones and restart them."),
        (
            "policy",
            "Battery problems may be reviewed by a support agent. A refund or replacement requires human review.",
        ),
    ]:
        r = client.post(
            "/api/v1/documents",
            headers=admin,
            data=dict(logical_document_key=category, category=category, product_id=str(product)),
            files=dict(file=(category + ".txt", body.encode(), "text/plain")),
        )
        assert r.status_code == 202, r.text
        d = r.json()
        run_document(d["job_id"])
        assert (
            client.post(
                f"/api/v1/documents/{d['id']}/approve", headers=admin, json=dict(approved=True)
            ).status_code
            == 200
        )
    if not os.environ.get("REVIEWIQ_P7_LIVE"):

        def provider(req, **kw):
            schema = json.loads(req.data)["format"]
            selected = {k: v["enum"][0] for k, v in schema["properties"].items()}
            return BytesIO(
                json.dumps(dict(done=True, message=dict(content=json.dumps(selected)))).encode()
            )

        monkeypatch.setattr(support, "urlopen", provider)
    # P7 must execute with every P6 entrypoint disabled.
    for name in ("metrics", "retrieve_reviews", "explain"):
        monkeypatch.setattr("app.intelligence." + name, lambda *a: pytest.fail("P6 invoked"))
    yield context


def new_ticket(w, text_value="My battery drains quickly.", product=None):
    c, e, p, o, a, r = w
    reply = c.post(
        "/api/v1/tickets",
        headers={**a, "Idempotency-Key": str(uuid4())},
        json=dict(product_id=str(product or p), ticket_text=text_value),
    )
    assert reply.status_code == 201, reply.text
    id = reply.json()["id"]
    reply = c.post(f"/api/v1/tickets/{id}/classify", headers=a, json={})
    assert reply.status_code == 200, reply.text
    return id, reply.json()["version"]


def make_draft(w, id, version):
    c, e, p, o, a, r = w
    response = c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=version))
    assert response.status_code == 200, response.text
    return response.json()


def test_workflow(workflow):
    w = workflow
    c, e, p, o, a, r = w
    id, v = new_ticket(w)
    first = make_draft(w, id, v)
    assert first["status"] == "awaiting_approval"
    edit_text = first["text"].replace(first["text"].split("\n\n")[0], support.OPENINGS[1])
    response = c.patch(
        f"/api/v1/tickets/{id}/drafts/{first['id']}",
        headers=a,
        json=dict(expected_revision=1, text=edit_text),
    )
    assert response.status_code == 200, response.text
    edited = response.json()
    assert edited["revision"] == 2 and edited["parent_action_id"] == first["id"]
    endpoint = f"/api/v1/tickets/{id}/drafts/{edited['id']}/decision"
    with ThreadPoolExecutor(2) as pool:
        outcomes = list(
            pool.map(
                lambda _: c.post(
                    endpoint, headers=a, json=dict(expected_revision=2, decision="approve")
                ).status_code,
                range(2),
            )
        )
    assert sorted(outcomes) == [200, 409]
    with e.connect() as db:
        assert (
            db.execute(
                text("SELECT text_hash FROM approvals WHERE action_id=:id"), dict(id=edited["id"])
            ).scalar_one()
            == hashlib.sha256(edit_text.encode()).hexdigest()
        )
    id2, v = new_ticket(w)
    rejected = make_draft(w, id2, v)
    endpoint = f"/api/v1/tickets/{id2}/drafts/{rejected['id']}/decision"
    assert (
        c.post(endpoint, headers=a, json=dict(expected_revision=1, decision="reject")).status_code
        == 422
    )
    assert (
        c.post(
            endpoint,
            headers=a,
            json=dict(expected_revision=1, decision="reject", reason="Please revise"),
        ).status_code
        == 200
    )
    detail = c.get(f"/api/v1/tickets/{id2}", headers=a).json()
    child = make_draft(w, id2, detail["version"])
    assert child["parent_action_id"] == rejected["id"]
    assert (
        c.post(endpoint, headers=a, json=dict(expected_revision=1, decision="approve")).status_code
        == 409
    )
    assert (
        c.post(
            f"/api/v1/tickets/{id2}/drafts/{child['id']}/decision",
            headers=a,
            json=dict(expected_revision=2, decision="approve"),
        ).status_code
        == 200
    )
    for sql in [
        "UPDATE support_actions SET text='changed' WHERE id=:id",
        "DELETE FROM support_actions WHERE id=:id",
        "UPDATE support_actions SET revision=99 WHERE id=:id",
        "UPDATE support_actions SET citations='[]' WHERE id=:id",
        "DELETE FROM approvals WHERE action_id=:id",
        "UPDATE approvals SET reason='changed' WHERE action_id=:id",
    ]:
        with pytest.raises(DBAPIError), e.begin() as db:
            db.execute(text(sql), dict(id=rejected["id"]))
    assert c.get(f"/api/v1/tickets/{id}", headers=r).status_code == 403
    if os.environ.get("REVIEWIQ_P7_LIVE"):
        folder = Path("../docs/reports/phase7")
        folder.mkdir(exist_ok=True)
        (folder / "live_workflow.json").write_text(
            json.dumps(
                [c.get(f"/api/v1/tickets/{t}", headers=a).json() for t in (id, id2)], indent=2
            )
        )
        print("LIVE_DRAFT", first["text"])


def test_failures(workflow, monkeypatch):
    c, e, p, o, a, r = workflow
    id, v = new_ticket(workflow, product=o)
    assert (
        c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=v)).status_code
        == 424
    )
    id, v = new_ticket(workflow, "I request a warranty replacement")
    assert (
        c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=v)).status_code
        == 424
    )
    id, v = new_ticket(workflow)

    def timeout(*args, **kw):
        raise TimeoutError()

    monkeypatch.setattr(support, "urlopen", timeout)
    assert (
        c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=v)).status_code
        == 424
    )
    with e.connect() as db:
        assert db.execute(text("SELECT count(*) FROM approvals")).scalar_one() == 0
        assert (
            db.execute(
                text("SELECT status FROM model_runs WHERE task='support_draft'")
            ).scalar_one()
            == "timeout"
        )


def test_revoked_policy_and_bad_edit(workflow):
    c, e, p, o, a, r = workflow
    id, v = new_ticket(workflow)
    draft = make_draft(workflow, id, v)
    path = f"/api/v1/tickets/{id}/drafts/{draft['id']}"
    assert (
        c.patch(
            path, headers=a, json=dict(expected_revision=1, text="Your refund is guaranteed.")
        ).status_code
        == 422
    )
    with e.begin() as db:
        db.execute(text("UPDATE documents SET is_approved=false WHERE category='policy'"))
    assert (
        c.post(
            path + "/decision", headers=a, json=dict(expected_revision=1, decision="approve")
        ).status_code
        == 424
    )
    assert (
        c.post(
            path + "/decision",
            headers=a,
            json=dict(expected_revision=1, decision="reject", reason="Policy withdrawn"),
        ).status_code
        == 200
    )


def test_provider_cannot_fabricate(workflow, monkeypatch):
    c, e, p, o, a, r = workflow
    monkeypatch.setattr(
        support,
        "urlopen",
        lambda *args, **kw: BytesIO(
            json.dumps(
                dict(
                    done=True,
                    message=dict(
                        content=json.dumps(
                            dict(
                                opening=support.OPENINGS[0],
                                guidance="A refund is guaranteed",
                                policy="fake",
                                next_question=support.CLOSINGS[0],
                            )
                        )
                    ),
                )
            ).encode()
        ),
    )
    id, v = new_ticket(workflow)
    assert (
        c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=v)).status_code
        == 424
    )
    with e.connect() as db:
        assert db.execute(text("SELECT count(*) FROM support_actions")).scalar_one() == 0


def test_order_guards(workflow):
    c, e, p, o, a, r = workflow
    id, v = new_ticket(workflow, "Please review my warranty replacement")
    with e.begin() as db:
        db.execute(
            text("UPDATE support_tickets SET order_reference='DEMO' WHERE id=:id"), dict(id=id)
        )
        order = uuid4()
        db.execute(
            text("""INSERT INTO mock_orders(id,reference,product_id,purchase_at,status,warranty_start,warranty_end)
            VALUES (:id,'DEMO',:product,current_date-10,'delivered',current_date-10,current_date+100)"""),
            dict(id=order, product=p),
        )
        db.execute(
            text("UPDATE support_tickets SET mock_order_id=:order WHERE id=:id"),
            dict(order=order, id=id),
        )
    assert c.get(f"/api/v1/tickets/{id}/order", headers=a).json()["status"] == "matched"
    # A valid order still cannot manufacture an applicable warranty document.
    assert (
        c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=v)).status_code
        == 424
    )
    with pytest.raises(DBAPIError), e.begin() as db:
        db.execute(text("UPDATE mock_orders SET status='refunded' WHERE id=:id"), dict(id=order))
    with e.begin() as db:
        db.execute(
            text("""INSERT INTO mock_orders(id,reference,product_id,purchase_at,status)
        VALUES (:id,'DEMO',:product,current_date,'delivered')"""),
            dict(id=uuid4(), product=o),
        )
    assert c.get(f"/api/v1/tickets/{id}/order", headers=a).json()["status"] == "unknown"


def test_support_migration_without_phase6(live_config):  # noqa: F811
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from app.db import make_engine

    engine = make_engine(live_config)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        command.upgrade(Config("alembic.ini"), "0006_support")
        tables = inspect(engine).get_table_names()
        assert "support_actions" in tables
        assert "review_search_index" not in tables
    finally:
        engine.dispose()


def test_pending_recovery_and_intake_replay(workflow):
    c, e, p, o, a, r = workflow
    headers = {**a, "Idempotency-Key": str(uuid4())}
    payload = dict(product_id=str(p), ticket_text="Battery drains.")
    one = c.post("/api/v1/tickets", headers=headers, json=payload)
    two = c.post("/api/v1/tickets", headers=headers, json=payload)
    assert one.status_code == two.status_code == 201 and one.json()["id"] == two.json()["id"]
    id = one.json()["id"]
    v = c.post(f"/api/v1/tickets/{id}/classify", headers=a, json={}).json()["version"]
    with e.begin() as db:
        db.execute(
            text("UPDATE support_tickets SET status='draft_pending' WHERE id=:id"), dict(id=id)
        )
    assert (
        c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=v)).status_code
        == 409
    )
    with e.begin() as db:
        db.execute(
            text("UPDATE support_tickets SET updated_at=now()-interval '181 seconds' WHERE id=:id"),
            dict(id=id),
        )
    action = make_draft(workflow, id, v)
    assert action["status"] == "awaiting_approval"
    assert len(c.get(f"/api/v1/tickets/{id}", headers=a).json()["actions"]) == 1


@pytest.mark.parametrize(
    "case", ["valid", "expired", "missing_dates", "wrong_product", "ambiguous"]
)
def test_warranty_order_applicability(workflow, case):
    c, e, p, o, a, r = workflow
    response = c.post(
        "/api/v1/documents",
        headers=a,
        data=dict(logical_document_key="warranty", category="warranty", product_id=str(p)),
        files=dict(
            file=(
                "warranty.txt",
                b"Warranty claims require an agent to inspect the product and verify purchase details.",
                "text/plain",
            )
        ),
    )
    doc = response.json()
    run_document(doc["job_id"])
    assert (
        c.post(
            f"/api/v1/documents/{doc['id']}/approve", headers=a, json=dict(approved=True)
        ).status_code
        == 200
    )
    ref = "DEMO-" + str(uuid4())
    with e.begin() as db:
        for _index in range(2 if case == "ambiguous" else 1):
            db.execute(
                text("""INSERT INTO mock_orders(id,reference,product_id,purchase_at,status,warranty_start,warranty_end)
              VALUES (:id,:ref,:product,current_date-10,'delivered',
              CASE WHEN :missing THEN NULL ELSE current_date-10 END,
              CASE WHEN :missing THEN NULL WHEN :expired THEN current_date-1 ELSE current_date+10 END)"""),
                dict(
                    id=uuid4(),
                    ref=ref,
                    product=o if case == "wrong_product" else p,
                    missing=case == "missing_dates",
                    expired=case == "expired",
                ),
            )
    response = c.post(
        "/api/v1/tickets",
        headers={**a, "Idempotency-Key": str(uuid4())},
        json=dict(
            product_id=str(p),
            ticket_text="Please review my warranty claim",
            mock_order_reference=ref,
        ),
    )
    assert response.status_code == 201
    id = response.json()["id"]
    version = c.post(f"/api/v1/tickets/{id}/classify", headers=a, json={}).json()["version"]
    draft = c.post(f"/api/v1/tickets/{id}/drafts", headers=a, json=dict(ticket_version=version))
    assert draft.status_code == (200 if case == "valid" else 424), draft.text
    with e.connect() as db:
        assert db.execute(text("SELECT count(*) FROM approvals")).scalar_one() == 0
