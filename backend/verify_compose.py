"""Check an already running Phase 1 stack and restore services after fault checks."""

import argparse
import json
import subprocess
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def wait_health(route: str, expected: int, dependency: str | None = None) -> None:
    deadline = monotonic() + 45
    while monotonic() < deadline:
        try:
            try:
                reply = urlopen(f"http://127.0.0.1:8000/health/{route}", timeout=12)
            except HTTPError as exc:
                reply = exc
            with reply:
                payload = json.load(reply)
                if reply.code == expected and (
                    dependency is None or payload["checks"].get(dependency) == "unavailable"
                ):
                    print(f"{route}: HTTP {expected} ({dependency or 'baseline'})")
                    return
        except (URLError, TimeoutError):
            pass
        sleep(1)
    raise RuntimeError(f"{route} did not return HTTP {expected} for {dependency or 'baseline'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", default=".env.phase1")
    parser.add_argument("--compose-override", action="append", default=[])
    args = parser.parse_args()
    compose = ["docker", "compose", "--env-file", args.env_file, "-f", "compose.yaml"]
    for override in args.compose_override:
        compose.extend(("-f", override))

    def run(*command: str) -> None:
        subprocess.run([*compose, *command], check=True, timeout=90)

    wait_health("ready", 200)
    run("exec", "-T", "worker", "python", "-m", "app.worker", "smoke")
    for dependency in ("postgres", "redis"):
        run("stop", dependency)
        try:
            wait_health("live", 200)
            wait_health("ready", 503, dependency)
        finally:
            run("start", dependency)
        wait_health("ready", 200)
        if dependency == "redis":
            run("restart", "worker")
    run("exec", "-T", "worker", "python", "-m", "app.worker", "smoke")


if __name__ == "__main__":
    main()
