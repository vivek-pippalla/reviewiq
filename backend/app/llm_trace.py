"""Small sanitizing helpers for provider-reported call metadata."""

from typing import Any


def provider_usage(envelope: object) -> tuple[int | None, int | None]:
    """Return nonnegative provider-reported token counts, or NULL-equivalent values."""
    if not isinstance(envelope, dict):
        return None, None

    def count(key: str) -> int | None:
        value: Any = envelope.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        return int(value)

    return count("prompt_eval_count"), count("eval_count")


def provider_model(envelope: object, fallback: str) -> str | None:
    """Return a bounded provider model identifier when the response supplies one."""
    if not isinstance(envelope, dict):
        return fallback[:200] if fallback else None
    value = envelope.get("model")
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        return fallback[:200] if fallback else None
    return value
