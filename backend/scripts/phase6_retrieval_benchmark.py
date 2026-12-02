"""Run the frozen Phase 6 retrieval benchmark on a dedicated empty PostgreSQL database."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid5

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.analytics import AnalyticsFilter
from app.db import make_engine
from app.embeddings import REVISION, VERSION
from app.intelligence import Question, ask
from app.models import Product, User
from app.review_retrieval import INDEX_VERSION, ReviewSearch, index_reviews, retrieve_reviews
from app.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).with_name("phase6_benchmark_fixture.json")
NAMESPACE = UUID("a2bf9852-e485-44d5-863d-5bfa02b40160")
PIPELINE = "phase6-benchmark-1"
START = datetime(2025, 1, 1, tzinfo=timezone.utc)
END = datetime(2030, 1, 1, tzinfo=timezone.utc)


class EmbeddingClient:
    """Keep one model-capable Python process warm for index and query embeddings."""

    def __init__(self) -> None:
        python = os.environ.get("REVIEWIQ_EMBEDDING_PYTHON")
        if not python:
            raise RuntimeError("set REVIEWIQ_EMBEDDING_PYTHON to the local pinned-model Python")
        child_env = os.environ.copy()
        child_env["PYTHONPATH"] = str(ROOT)
        self.process = subprocess.Popen(
            [python, str(Path(__file__).with_name("phase6_embedding_sidecar.py"))],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=child_env,
        )

    def __call__(self, texts: list[str]) -> list[list[float]]:
        assert self.process.stdin is not None and self.process.stdout is not None
        self.process.stdin.write(json.dumps(texts) + "\n")
        self.process.stdin.flush()
        response = json.loads(self.process.stdout.readline())
        if isinstance(response, dict):
            raise RuntimeError(
                "pinned_embedding_sidecar_failed:" + response.get("error", "unknown")
            )
        return response

    def close(self) -> None:
        if self.process.stdin:
            self.process.stdin.close()
        self.process.wait(timeout=30)


def stable_id(value: str) -> UUID:
    return uuid5(NAMESPACE, value)


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def write_json_atomic(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def assert_empty_or_frozen_fixture(engine, fixture: dict) -> bool:
    """Return true for empty DB; permit resume only for this exact isolated fixture."""
    with engine.connect() as connection:
        tables = set(
            connection.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname='public'")
            ).scalars()
        )
        if "reviews" not in tables:
            return True
        allowed = {
            "users",
            "products",
            "ingestion_jobs",
            "model_runs",
            "reviews",
            "review_predictions",
            "review_aspects",
            "review_search_index",
            "retrieval_runs",
            "alembic_version",
        }
        populated = {}
        preparer = connection.dialect.identifier_preparer
        for table in tables - {"alembic_version"}:
            quoted = preparer.quote(table)
            count = connection.exec_driver_sql(f"SELECT count(*) FROM {quoted}").scalar_one()
            if count:
                populated[table] = count
        if any(table not in allowed for table in populated):
            raise RuntimeError("benchmark_database_contains_unexpected_tables")
        source_tables = (
            "users",
            "products",
            "ingestion_jobs",
            "model_runs",
            "reviews",
            "review_predictions",
            "review_aspects",
            "review_search_index",
        )
        counts = {
            table: connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
            for table in source_tables
            if table in tables
        }
        if not any(counts.values()):
            return True
        expected = {
            "users": 1,
            "products": len(fixture["products"]),
            "ingestion_jobs": 1,
            "reviews": len(fixture["reviews"]),
            "review_predictions": len(fixture["reviews"]),
            "review_aspects": sum(len(review["aspects"]) for review in fixture["reviews"]),
        }
        if any(counts.get(table) != count for table, count in expected.items()):
            raise RuntimeError("benchmark_database_contains_unexpected_rows")
        rows = connection.execute(
            text("""SELECT r.external_review_id,r.raw_text,p.external_product_id
            FROM reviews r JOIN products p ON p.id=r.product_id ORDER BY r.external_review_id""")
        ).all()
        frozen = {
            review["id"]: (review["text"], review["product"]) for review in fixture["reviews"]
        }
        if {key: (body, product) for key, body, product in rows} != frozen:
            raise RuntimeError("benchmark_database_fixture_mismatch")
        if counts.get("review_search_index", 0) not in (0, len(fixture["reviews"])):
            raise RuntimeError("benchmark_database_index_mismatch")
        model_runs = connection.execute(text("SELECT task,request_id FROM model_runs")).all()
        if any(
            task not in {"phase6-benchmark", "review_intelligence"}
            or request_id not in {"phase6-benchmark", "phase6-live-ollama"}
            for task, request_id in model_runs
        ):
            raise RuntimeError("benchmark_database_contains_unexpected_model_runs")
        if len(model_runs) > 2:
            raise RuntimeError("benchmark_database_contains_unexpected_model_runs")
        unexpected_retrieval = connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM retrieval_runs WHERE request_id NOT IN ('phase6-benchmark','phase6-live-ollama'))"
            )
        ).scalar_one()
        if unexpected_retrieval:
            raise RuntimeError("benchmark_database_contains_unexpected_retrieval_runs")
        return False


def seed(engine, fixture: dict) -> tuple[User, dict[str, UUID]]:
    actor_id = stable_id("actor")
    product_ids = {key: stable_id("product:" + key) for key in fixture["products"]}
    job_id = stable_id("job")
    run_id = stable_id("model-run")
    with Session(engine) as db:
        db.add(
            User(
                id=actor_id,
                email="phase6-benchmark@example.test",
                password_hash="unused",
                role="analyst",
                is_active=True,
            )
        )
        for product in fixture["products"]:
            db.add(Product(id=product_ids[product], external_product_id=product, name=product))
        db.flush()
        db.execute(
            text("""INSERT INTO ingestion_jobs(id,kind,source_system,requested_by,request_id)
            VALUES (:id,'documents','phase6-benchmark',:actor,'phase6-benchmark')"""),
            {"id": job_id, "actor": actor_id},
        )
        db.execute(
            text("""INSERT INTO model_runs(id,run_granularity,task,request_id,model_name,pipeline_version,status)
            VALUES (:id,'batch','phase6-benchmark','phase6-benchmark','fixture',:pipeline,'succeeded')"""),
            {"id": run_id, "pipeline": PIPELINE},
        )
        for review in fixture["reviews"]:
            review_id = stable_id("review:" + review["id"])
            content_hash = sha256(review["text"].encode())
            db.execute(
                text("""INSERT INTO reviews
              (id,source_system,external_review_id,product_id,raw_text,rating,reviewed_at,source_label,ingestion_job_id,raw_hash,content_hash)
              VALUES (:id,'phase6-benchmark',:external,:product,:body,4,'2026-06-15',:label,:job,:hash,:hash)"""),
                {
                    "id": review_id,
                    "external": review["id"],
                    "product": product_ids[review["product"]],
                    "body": review["text"],
                    "label": review["label"],
                    "job": job_id,
                    "hash": content_hash,
                },
            )
            db.execute(
                text("""INSERT INTO review_predictions
              (id,review_id,job_id,pipeline_version,result_version,bilstm_model_run_id,status,native_label,model_score,resolved_label,provenance)
              VALUES (:id,:review,:job,:pipeline,1,:run,'succeeded',:label,0.75,:label,'{}')"""),
                {
                    "id": stable_id("prediction:" + review["id"]),
                    "review": review_id,
                    "job": job_id,
                    "pipeline": PIPELINE,
                    "run": run_id,
                    "label": review["label"],
                },
            )
            for aspect in review["aspects"]:
                db.execute(
                    text("""INSERT INTO review_aspects
                  (id,review_id,model_run_id,pipeline_version,result_version,aspect_key,sentiment)
                  VALUES (:id,:review,:run,:pipeline,1,:aspect,:label)"""),
                    {
                        "id": stable_id("aspect:" + review["id"] + ":" + aspect),
                        "review": review_id,
                        "run": run_id,
                        "pipeline": PIPELINE,
                        "aspect": aspect,
                        "label": review["label"],
                    },
                )
        db.commit()
        return db.get(User, actor_id), product_ids


def rank_metrics(ranked: list[str], relevant: set[str]) -> dict[str, float | int]:
    recall = len(set(ranked[:5]) & relevant) / len(relevant)
    reciprocal = next(
        (1 / index for index, item in enumerate(ranked[:10], 1) if item in relevant), 0.0
    )
    return {"recall_at_5": recall, "mrr_at_10": reciprocal}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live-ollama",
        action="store_true",
        help="Make exactly one mixed request to the configured Ollama provider.",
    )
    parser.add_argument(
        "--live-only",
        action="store_true",
        help="Index the frozen fixture and capture one live mixed request without running retrieval benchmark queries.",
    )
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    if args.live_only:
        args.live_ollama = True
    if args.output is None:
        args.output = ROOT.parent / (
            "docs/reports/PHASE6_LIVE_RESPONSE.json"
            if args.live_only
            else "docs/reports/PHASE6_RETRIEVAL_BENCHMARK.json"
        )
    fixture_bytes = FIXTURE.read_bytes()
    fixture = json.loads(fixture_bytes)
    settings = Settings()
    engine = make_engine(settings)
    try:
        assert_empty_or_frozen_fixture(engine, fixture)
        with engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        cfg = Config(str(ROOT / "alembic.ini"))
        command.upgrade(cfg, "head")
        empty = assert_empty_or_frozen_fixture(engine, fixture)
        if empty:
            actor, products = seed(engine, fixture)
        else:
            actor_id = stable_id("actor")
            actor = User(
                id=actor_id,
                email="phase6-benchmark@example.test",
                password_hash="unused",
                role="analyst",
                is_active=True,
            )
            products = {key: stable_id("product:" + key) for key in fixture["products"]}
        model_python = os.environ["REVIEWIQ_EMBEDDING_PYTHON"]
        model_runtime = json.loads(
            subprocess.check_output(
                [
                    model_python,
                    "-c",
                    "import json,sys,torch,transformers; print(json.dumps({'python':sys.version.split()[0], 'torch':torch.__version__, 'transformers':transformers.__version__}))",
                ],
                text=True,
            ).splitlines()[-1]
        )
        embedding_client = EmbeddingClient()
        import app.review_retrieval as review_retrieval_module

        review_retrieval_module.embed = embedding_client
        try:
            index_batches = []
            with Session(engine) as db:
                indexed = index_reviews(db)
            index_batches.append(indexed)
            while indexed:
                # Indexing is bounded by the production worker's default batch size.
                with Session(engine) as db:
                    indexed = index_reviews(db)
                index_batches.append(indexed)

            config = {
                "index_version": INDEX_VERSION,
                "embedding_model": VERSION,
                "top_k": 10,
                "union_order": "vector-first, then unseen lexical hits",
                "union_repeat_check": True,
                "fts_config": "english",
                "methods": ["vector", "lexical", "union"],
            }
            records: dict[str, list[dict]] = {name: [] for name in config["methods"]}
            violations = {name: 0 for name in config["methods"]}
            if not args.live_only:
                with Session(engine) as db:
                    for query in fixture["queries"]:
                        product_id = products[query["product"]]
                        filters = AnalyticsFilter(
                            pipeline_version=PIPELINE,
                            product_ids=(product_id,),
                            date_from=START,
                            date_to=END,
                        )
                        relevant = set(query["relevant"])
                        for method in config["methods"]:
                            result = retrieve_reviews(
                                db,
                                actor,
                                "phase6-benchmark",
                                ReviewSearch(
                                    **filters.model_dump(),
                                    query=query["query"],
                                    method=method,
                                    top_k=config["top_k"],
                                ),
                            )
                            ranked = [
                                next(
                                    review["id"]
                                    for review in fixture["reviews"]
                                    if stable_id("review:" + review["id"]) == UUID(hit["source_id"])
                                )
                                for hit in result["hits"]
                            ]
                            repeated = None
                            if method == "union":
                                repeated = retrieve_reviews(
                                    db,
                                    actor,
                                    "phase6-benchmark",
                                    ReviewSearch(
                                        **filters.model_dump(),
                                        query=query["query"],
                                        method=method,
                                        top_k=config["top_k"],
                                    ),
                                )["hits"]
                            violations[method] += sum(
                                hit["product_id"] != str(product_id) for hit in result["hits"]
                            )
                            records[method].append(
                                {
                                    "query_id": query["id"],
                                    "ranked_ids": ranked,
                                    "duplicate_hit_count": len(ranked) - len(set(ranked)),
                                    "stable_repeat": repeated is None or result["hits"] == repeated,
                                    **rank_metrics(ranked, relevant),
                                }
                            )
            summary = {}
            if not args.live_only:
                for method, cases in records.items():
                    summary[method] = {
                        "recall_at_5": sum(c["recall_at_5"] for c in cases) / len(cases),
                        "mrr_at_10": sum(c["mrr_at_10"] for c in cases) / len(cases),
                        "product_filter_violations": violations[method],
                        "duplicate_hit_count": sum(c["duplicate_hit_count"] for c in cases),
                        "stable_repeats": all(c["stable_repeat"] for c in cases),
                        "queries": cases,
                    }

            live = None
            if args.live_ollama:
                with Session(engine, expire_on_commit=False) as db:
                    request = SimpleNamespace(
                        state=SimpleNamespace(request_id="phase6-live-ollama")
                    )
                    filters = AnalyticsFilter(
                        pipeline_version=PIPELINE,
                        product_ids=(products["headphones-a"],),
                        date_from=START,
                        date_to=END,
                        aspect="battery",
                    )
                    capture_path = (
                        args.output
                        if args.live_only
                        else args.output.with_name("PHASE6_LIVE_RESPONSE.json")
                    )
                    capture_path = (
                        capture_path if capture_path.is_absolute() else ROOT.parent / capture_path
                    )
                    response = ask(
                        Question(
                            **filters.model_dump(),
                            question="How many reviews and explain why",
                        ),
                        request,
                        db,
                        actor,
                    )
                    # Persist the exact API result before any trace lookup or report metadata.
                    captured_response = {
                        **{key: value for key, value in response.items() if key != "sql_metrics"},
                        "sql_metrics": response["sql_metrics"].model_dump(mode="json")
                        if response["sql_metrics"] is not None
                        else None,
                    }
                    capture = {
                        "question": "How many reviews and explain why",
                        "response": captured_response,
                    }
                    write_json_atomic(capture_path, capture)
                    persisted_hits = db.execute(
                        text("SELECT hits FROM retrieval_runs WHERE id=:id"),
                        {"id": response["retrieval_run_id"]},
                    ).scalar_one()
                    model_run = db.execute(
                        text("""SELECT provider,model_name,prompt_version,prompt_hash,status
                            FROM model_runs WHERE id=:id"""),
                        {"id": response["model_run_id"]},
                    ).one()
                    total = next(
                        row.value
                        for row in response["sql_metrics"].rows
                        if row.metric_id == "total_reviews"
                    )
                    citation_ids = {hit["citation_id"] for hit in persisted_hits}
                    live = {
                        "intent": response["intent"],
                        "status": response["status"],
                        "sql_total_reviews": str(total),
                        "numeric_text": list(response["numeric_text"]),
                        "qualitative_text": response["qualitative_text"],
                        "citations": response["citations"],
                        "citations_resolve_to_persisted_run": all(
                            citation["citation_id"] in citation_ids
                            for citation in response["citations"]
                        ),
                        "retrieval_run_id": response["retrieval_run_id"],
                        "model_run_id": response["model_run_id"],
                        "trace": dict(
                            zip(
                                (
                                    "provider",
                                    "model_name",
                                    "prompt_version",
                                    "prompt_hash",
                                    "status",
                                ),
                                model_run,
                                strict=True,
                            )
                        ),
                        "expected_sql_total_reviews": 4,
                        "persisted_hit_count": len(persisted_hits),
                        "outcome_classification": (
                            "answered_with_citations"
                            if response["status"] == "answered" and response["citations"]
                            else "pre_generation_abstention_no_hits"
                            if not persisted_hits
                            else "provider_or_validation_failure"
                            if response["status"] == "generation_unavailable"
                            else "model_abstained_despite_retrieved_evidence"
                        ),
                        "sql_metrics_authoritative": str(total) == "4"
                        and bool(response["numeric_text"]),
                    }
                    # Preserve the actual API response before environment metadata or the
                    # aggregate benchmark report can fail. This artifact is the live evidence.
                    capture.update({"live_evidence": live, "persisted_hits": persisted_hits})
                    write_json_atomic(capture_path, capture)
            else:
                with Session(engine) as db:
                    prior_run = (
                        db.execute(
                            text("""SELECT id,provider,model_name,prompt_version,prompt_hash,status
                            FROM model_runs WHERE request_id='phase6-live-ollama'
                            ORDER BY started_at DESC LIMIT 1""")
                        )
                        .mappings()
                        .first()
                    )
                    prior_retrieval = (
                        db.execute(
                            text("""SELECT id,hits FROM retrieval_runs
                            WHERE request_id='phase6-live-ollama' ORDER BY created_at DESC LIMIT 1""")
                        )
                        .mappings()
                        .first()
                    )
                    if prior_run:
                        live = {
                            "observed_once": True,
                            "response_captured": False,
                            "limitation": "The one live call ran before the benchmark artifact write failed; no second provider call was made.",
                            "model_run_id": str(prior_run["id"]),
                            "trace": {
                                "provider": prior_run["provider"],
                                "model_name": prior_run["model_name"],
                                "prompt_version": prior_run["prompt_version"],
                                "prompt_hash": prior_run["prompt_hash"],
                                "status": prior_run["status"],
                            },
                            "retrieval_run_id": str(prior_retrieval["id"])
                            if prior_retrieval
                            else None,
                            "persisted_hit_count": len(prior_retrieval["hits"])
                            if prior_retrieval
                            else None,
                            "candidate_citation_ids": [
                                hit["citation_id"] for hit in prior_retrieval["hits"]
                            ]
                            if prior_retrieval
                            else [],
                            "citation_response_verification": "not verified; output was not retained",
                        }

            with engine.connect() as connection:
                pg_version = connection.execute(text("SHOW server_version")).scalar_one()
                vector_version = connection.execute(
                    text("SELECT extversion FROM pg_extension WHERE extname='vector'")
                ).scalar_one()
                indexed_rows = connection.execute(
                    text("SELECT count(*) FROM review_search_index")
                ).scalar_one()
            report = {
                "benchmark_id": fixture["dataset_id"],
                "dataset_sha256": sha256(fixture_bytes),
                "config_sha256": sha256(json.dumps(config, sort_keys=True).encode()),
                "config": config,
                "environment": {
                    "python": platform.python_version(),
                    "postgresql": pg_version,
                    "pgvector": vector_version,
                    "embedding_version": VERSION,
                    "embedding_revision": REVISION,
                    "embedding_runtime": model_runtime,
                },
                "indexing": {
                    "indexed_rows": indexed_rows,
                    "new_rows_this_run": sum(index_batches),
                    "batch_returns_this_run": index_batches,
                },
                "results": {} if args.live_only else summary,
                "live_ollama": live,
            }
            output = args.output if args.output.is_absolute() else ROOT.parent / args.output
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(json.dumps(report, indent=2, sort_keys=True))
        finally:
            embedding_client.close()
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
