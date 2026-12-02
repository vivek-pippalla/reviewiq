import argparse
from importlib.util import find_spec
from pathlib import Path
from time import monotonic, sleep

from pydantic import ValidationError
from rq import Queue, Worker

from app.db import make_engine
from app.ingestion_dispatch import reconcile
from app.main import queue_connection
from app.settings import QueueSettings, Settings


def ping() -> str:
    return "pong"


def run_worker(queue: Queue, settings: Settings) -> None:
    if settings.nlp_enabled:
        # Check availability without importing TensorFlow or opening model files before fork.
        for module in (
            "tensorflow",
            "torch",
            "transformers",
            "spacy",
            "sentencepiece",
            "summary_component",
            "absa_component",
            "nlp_runtime",
        ):
            if find_spec(module) is None:
                raise RuntimeError("nlp_worker_dependency_missing")
        for path in (settings.bilstm_model_path, settings.bilstm_tokenizer_path):
            if path is None or not Path(path).is_file():
                raise RuntimeError("nlp_worker_artifact_missing")
    engine = make_engine(settings)

    class IngestionWorker(Worker):
        @property
        def dequeue_timeout(self) -> int:
            return 5

        def run_maintenance_tasks(self) -> None:
            super().run_maintenance_tasks()  # type: ignore[no-untyped-call]
            try:
                reconcile(engine, queue, include_nlp=settings.nlp_enabled)
            finally:
                # Never leave inherited live PostgreSQL sockets for an RQ fork.
                engine.dispose()

    worker = IngestionWorker(
        [queue],
        connection=queue.connection,
        maintenance_interval=5,
        log_job_description=False,
    )
    worker.work()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["run", "smoke", "reconcile", "index-reviews"])
    args = parser.parse_args()
    if args.command == "index-reviews":
        from sqlalchemy.orm import Session

        from app.review_retrieval import index_reviews

        engine = make_engine(Settings())
        try:
            with Session(engine) as db:
                print(f"Indexed {index_reviews(db)} reviews")
        finally:
            engine.dispose()
        return
    try:
        settings = QueueSettings()
    except ValidationError:
        raise SystemExit("Invalid ReviewIQ queue configuration") from None
    with queue_connection(settings) as connection:
        queue = Queue(settings.queue_name, connection=connection, default_timeout=15)
        if args.command in {"run", "reconcile"}:
            try:
                db_settings = Settings()
            except ValidationError:
                raise SystemExit("Invalid ReviewIQ worker database configuration") from None
            if args.command == "run":
                run_worker(queue, db_settings)
            else:
                engine = make_engine(db_settings)
                try:
                    reconcile(engine, queue, include_nlp=db_settings.nlp_enabled)
                finally:
                    engine.dispose()
            return
        job = queue.enqueue("app.worker.ping", result_ttl=30, failure_ttl=30)
        deadline = monotonic() + 20
        while monotonic() < deadline:
            if job.is_failed:
                raise SystemExit("RQ smoke job failed")
            if job.return_value() == "pong":
                print("RQ worker smoke passed")
                return
            sleep(0.25)
        raise SystemExit("RQ smoke job timed out")


if __name__ == "__main__":
    main()
