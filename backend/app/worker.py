import argparse
from time import monotonic, sleep

from pydantic import ValidationError
from rq import Queue, Worker

from app.main import queue_connection
from app.settings import QueueSettings


def ping() -> str:
    return "pong"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["run", "smoke"])
    args = parser.parse_args()
    try:
        settings = QueueSettings()
    except ValidationError:
        raise SystemExit("Invalid ReviewIQ queue configuration") from None
    with queue_connection(settings) as connection:
        queue = Queue(settings.queue_name, connection=connection, default_timeout=15)
        if args.command == "run":
            Worker([queue], connection=connection).work()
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
