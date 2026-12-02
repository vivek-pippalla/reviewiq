import hashlib
import os
import subprocess
from pathlib import Path
from time import monotonic, sleep
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from httpx import Client
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import make_engine
from app.ingestion_csv import CsvProblem, normalize, parse_csv
from app.ingestion_repo import one
from app.ingestion_work import claim, process
from app.security import issue_token
from app.settings import Settings

ROOT = Path(__file__).resolve().parents[2]
REVIEWS = "/api/v1/ingestions/reviews"
JOBS = "/api/v1/jobs"
MIXED = Path(__file__).parent / "fixtures" / "reviews_mixed.csv"
HEADER = b"external_review_id,product_external_id,review_text,rating\n"


def test_csv_contract() -> None:
    data = MIXED.read_bytes()
    assert len(parse_csv(b"\xef\xbb\xbf" + data, "reviews_csv")) == 6
    with pytest.raises(CsvProblem, match="invalid_columns"):
        parse_csv(b"\xef\xbb\xbf" + data, "reviews_csv", allow_bom=False)
    row = normalize(parse_csv(data, "reviews_csv")[0], "reviews_csv")
    assert row.raw_text == "  Clear audio.  "
    assert row.timestamp is not None and row.timestamp.isoformat() == "2026-11-28T06:30:00+00:00"
    for payload, code in (
        (HEADER + b'r1,p,"open,5', "malformed_csv"),
        (HEADER + b"\xff", "invalid_encoding"),
        (HEADER + b"r1,p,t,5\n" * 10_001, "too_many_rows"),
    ):
        with pytest.raises(CsvProblem, match=code):
            parse_csv(payload, "reviews_csv")
    with pytest.raises(CsvProblem, match="invalid_timestamp"):
        normalize(
            parse_csv(data.replace(b"T12:00:00+05:30", b"T12:00:00"), "reviews_csv")[0],
            "reviews_csv",
        )


def setup_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    password = os.getenv("REVIEWIQ_TEST_POSTGRES_PASSWORD")
    project = os.getenv("COMPOSE_PROJECT_NAME", "")
    if not password or not project.startswith("reviewiq-p3check-"):
        pytest.skip("run scripts/validate_phase3.cmd for disposable PostgreSQL/Redis and RQ")
    for key, value in {
        "POSTGRES_USER": "reviewiq",
        "POSTGRES_DB": "reviewiq",
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PORT": os.environ["REVIEWIQ_TEST_POSTGRES_PORT"],
        "POSTGRES_PASSWORD": password,
        "REDIS_HOST": "127.0.0.1",
        "REDIS_PORT": os.environ["REVIEWIQ_TEST_REDIS_PORT"],
        "JWT_SECRET": uuid4().hex + uuid4().hex,
        "UPLOAD_DIR": str(tmp_path),
    }.items():
        monkeypatch.setenv("REVIEWIQ_" + key, value)
    return Settings()


def docker(*args: str, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            ".env.phase1.example",
            "-f",
            "compose.yaml",
            "-f",
            "docs/phase2-test.compose.yaml",
            *args,
        ],
        cwd=ROOT,
        check=True,
        text=True,
        capture_output=capture,
        timeout=45,
    )


def wait_state(
    client: Client, job: str, headers: dict[str, str], state: str, timeout: int = 75
) -> dict[str, object]:
    until = monotonic() + timeout
    view = {}
    while monotonic() < until:
        response = client.get(f"{JOBS}/{job}", headers=headers)
        assert response.status_code == 200
        view = response.json()
        if view["state"] == state:
            return dict(view)
        sleep(0.35)
    pytest.fail(f"Expected {state}; observed {view}")


def stored_checksum(job: str) -> str:
    result = docker(
        "exec",
        "-T",
        "api",
        "sha256sum",
        f"/var/lib/reviewiq/uploads/{UUID(job).hex}.csv",
        capture=True,
    )
    return result.stdout.split()[0]


def test_live_ingestion_and_recovery(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    config = setup_config(monkeypatch, tmp_path)
    secret = os.environ["REVIEWIQ_TEST_JWT_SECRET"]
    engine = make_engine(config)
    cfg = Config(str(ROOT / "backend/alembic.ini"))
    try:
        # Validate downgrade leaves the Phase 2 schema and that re-upgrade restores the exact FK.
        command.downgrade(cfg, "0001_core")
        assert "ingestion_jobs" not in inspect(engine).get_table_names()
        assert len(inspect(engine).get_foreign_keys("model_runs")) == 1
        command.upgrade(cfg, "0002_ingestion")
        assert all(
            fk["referred_table"] != "mock_orders"
            for fk in inspect(engine).get_foreign_keys("support_tickets")
        )
        command.upgrade(cfg, "head")
        schema = inspect(engine)
        assert any(
            fk["referred_table"] == "ingestion_jobs" for fk in schema.get_foreign_keys("model_runs")
        )
        assert any(
            fk["referred_table"] == "mock_orders"
            for fk in schema.get_foreign_keys("support_tickets")
        )
        with Session(engine) as db, db.begin():
            ids = {role: uuid4() for role in ("admin", "analyst", "support")}
            for role, identity in ids.items():
                db.execute(
                    text(
                        "INSERT INTO users(id,email,password_hash,role) VALUES (:id,:email,'unused',:role)"
                    ),
                    dict(id=identity, email=f"phase3-{role}@demo.invalid", role=role),
                )
            product = uuid4()
            db.execute(
                text(
                    "INSERT INTO products(id,external_product_id,name) VALUES (:id,'phase3-product','Fixture')"
                ),
                dict(id=product),
            )
        headers = {
            role: {"Authorization": "Bearer " + issue_token(identity, secret, 900)}
            for role, identity in ids.items()
        }
        admin, analyst, support = (headers[k] for k in ("admin", "analyst", "support"))
        with Client(base_url="http://127.0.0.1:8000", timeout=15) as client:

            def upload(
                payload: bytes,
                source: str,
                key: str | None = None,
                auth: dict[str, str] = analyst,
                url: str = REVIEWS,
            ):
                form = {"source_system": source}
                if key:
                    form["idempotency_key"] = key
                return client.post(
                    url, headers=auth, data=form, files={"file": ("rows.csv", payload, "text/csv")}
                )

            mixed = MIXED.read_bytes()
            assert upload(mixed, "channel", auth={}).status_code == 401
            assert upload(mixed, "channel", auth=support).status_code == 403
            bad = upload(HEADER + b'r1,p,"open,5', "channel")
            assert bad.status_code == 422 and bad.json()["code"] == "malformed_csv"
            assert upload(b"x" * (10 * 1024 * 1024 + 65_537), "channel").status_code == 413
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: upload(mixed, "channel", "upload-key"), range(2)))
            assert all(r.status_code == 202 for r in results), [
                (r.status_code, r.text) for r in results
            ]
            job = results[0].json()["job_id"]
            assert all(r.json()["job_id"] == job for r in results)
            assert results[0].headers["Location"] == f"{JOBS}/{job}"
            assert (
                upload(mixed + b"r5,phase3-product,new,1,\n", "channel", "upload-key").status_code
                == 409
            )
            assert client.get(f"{JOBS}/{job}", headers=support).status_code == 404
            assert client.get(JOBS, headers=analyst).status_code == 403
            assert client.get(JOBS, headers=admin).status_code == 200
            view = wait_state(client, job, analyst, "partial")
            assert [
                view[f"{k}_count"]
                for k in ("input", "accepted", "rejected", "duplicate", "conflict")
            ] == [6, 2, 2, 1, 1]
            assert view["file_hash"] == hashlib.sha256(mixed).hexdigest()
            assert stored_checksum(job) == view["file_hash"]
            outcomes = client.get(f"{JOBS}/{job}/records", headers=analyst).json()["items"]
            assert [r["outcome"] for r in outcomes] == [
                "accepted",
                "duplicate",
                "conflict",
                "rejected",
                "rejected",
                "accepted",
            ]
            with Session(engine) as db, db.begin():
                actual = one(
                    db,
                    "SELECT raw_text,ingestion_job_id FROM reviews WHERE source_system='channel' AND external_review_id='r1'",
                )
                assert (
                    actual is not None
                    and actual["raw_text"] == "  Clear audio.  "
                    and str(actual["ingestion_job_id"]) == job
                )
                db.execute(
                    text(
                        "INSERT INTO products(id,external_product_id,name) VALUES (:id,'phase3-later','Later')"
                    ),
                    {"id": uuid4()},
                )
            assert (
                client.post(
                    f"{JOBS}/{job}/retry", headers=admin, json={"mode": "failed_only"}
                ).status_code
                == 202
            )
            retried = wait_state(client, job, analyst, "partial")
            assert (
                retried["accepted_count"] == 3
                and retried["rejected_count"] == 1
                and retried["attempt"] == 2
            )
            tickets = b"external_ticket_id,product_external_id,ticket_text\nt1,phase3-product,Keep this ticket\n"
            ticket_job = upload(tickets, "channel", auth=support, url="/api/v1/ingestions/tickets")
            assert ticket_job.status_code == 202
            wait_state(client, ticket_job.json()["job_id"], support, "succeeded")
            payload = {"product_id": str(product), "ticket_text": "  API ticket  "}
            idem = {**support, "Idempotency-Key": "p3-api"}
            assert client.post("/api/v1/tickets", headers=support, json=payload).status_code == 422
            assert client.post("/api/v1/tickets", headers=analyst, json=payload).status_code == 403
            first = client.post("/api/v1/tickets", headers=idem, json=payload)
            assert first.status_code == 201
            assert (
                client.post("/api/v1/tickets", headers=idem, json=payload).json()["id"]
                == first.json()["id"]
            )
            assert (
                client.post(
                    "/api/v1/tickets", headers=idem, json={**payload, "ticket_text": "changed"}
                ).status_code
                == 409
            )

            docker("stop", "worker", "redis")
            recovery = upload(HEADER + b"r1,phase3-product,recovered,4\n", "outage")
            assert recovery.status_code == 202, recovery.text
            recovery_id = recovery.json()["job_id"]
            with Session(engine) as db:
                pending = one(
                    db,
                    "SELECT state,attempt,dispatch_at>now() AS reserved FROM ingestion_jobs WHERE id=:id",
                    id=UUID(recovery_id),
                )
                assert (
                    pending is not None
                    and pending["state"] == "queued"
                    and pending["attempt"] == 0
                    and pending["reserved"]
                )
            docker("up", "-d", "--wait", "redis")
            docker("start", "worker")
            assert wait_state(client, recovery_id, analyst, "succeeded")["accepted_count"] == 1

            # Model an interrupted worker by durably claiming, then expiring its generation before work.
            docker("stop", "worker")
            abandoned = upload(HEADER + b"r1,phase3-product,abandoned,3\n", "interrupted")
            abandoned_id = UUID(abandoned.json()["job_id"])
            old = uuid4()
            assert claim(engine, abandoned_id, old)
            with Session(engine) as db, db.begin():
                db.execute(
                    text(
                        "UPDATE ingestion_jobs SET lease_until=now()-interval '1 second' WHERE id=:id"
                    ),
                    {"id": abandoned_id},
                )
            process(engine, config, abandoned_id, old)
            with Session(engine) as db:
                assert one(db, "SELECT id FROM reviews WHERE source_system='interrupted'") is None
            docker("start", "worker")
            result = wait_state(client, str(abandoned_id), analyst, "succeeded")
            assert result["attempt"] == 2

            # Force the row ledger write to fail after the source INSERT, then check rollback and retry.
            docker("stop", "worker")
            injected = upload(HEADER + b"r1,phase3-product,rollback,3\n", "rollback")
            injected_id = UUID(injected.json()["job_id"])
            with Session(engine) as db, db.begin():
                db.execute(
                    text("""
                    CREATE FUNCTION phase3_test_abort() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN RAISE EXCEPTION 'synthetic ledger failure'; END; $$
                """)
                )
                db.execute(
                    text("""
                    CREATE TRIGGER phase3_test_abort BEFORE INSERT ON ingestion_job_records
                    FOR EACH ROW EXECUTE FUNCTION phase3_test_abort()
                """)
                )
            docker("start", "worker")
            wait_state(client, str(injected_id), analyst, "retry_wait", timeout=10)
            with Session(engine) as db, db.begin():
                assert one(db, "SELECT id FROM reviews WHERE source_system='rollback'") is None
                db.execute(text("DROP TRIGGER phase3_test_abort ON ingestion_job_records"))
                db.execute(text("DROP FUNCTION phase3_test_abort()"))
            assert wait_state(client, str(injected_id), analyst, "succeeded")["accepted_count"] == 1

            with Session(engine) as db, db.begin():
                evaluation = uuid4()
                db.execute(
                    text("""
                    INSERT INTO ingestion_jobs(id,kind,source_system,requested_by,request_id)
                    VALUES (:id,'evaluation','internal',:actor,'phase3-eval-contract')
                """),
                    dict(id=evaluation, actor=ids["admin"]),
                )
            assert "input_count" not in client.get(f"{JOBS}/{evaluation}", headers=admin).json()
            with Session(engine) as db:
                with pytest.raises(IntegrityError):
                    db.execute(
                        text("""
                        INSERT INTO ingestion_job_records(job_id,job_kind,row_number,outcome)
                        VALUES (:id,'evaluation',1,'accepted')
                    """),
                        {"id": evaluation},
                    )
                db.rollback()
                with pytest.raises(IntegrityError):
                    db.execute(
                        text("UPDATE ingestion_jobs SET state='partial' WHERE id=:id"),
                        {"id": evaluation},
                    )
    finally:
        engine.dispose()
