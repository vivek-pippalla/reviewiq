import csv
import io
from dataclasses import dataclass
from datetime import datetime, timezone
from re import fullmatch

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 10_000
MAX_TEXT = 20_000
CSV_KINDS = ("reviews_csv", "tickets_csv")


class CsvProblem(ValueError):
    def __init__(self, code: str, status: int = 422) -> None:
        self.code = code
        self.status = status
        super().__init__(code)


def parse_csv(data: bytes, kind: str, *, allow_bom: bool = True) -> list[dict[str, str] | None]:
    if len(data) > MAX_BYTES:
        raise CsvProblem("file_too_large", 413)
    if b"\0" in data:
        raise CsvProblem("invalid_encoding", 415)
    try:
        text = data.decode("utf-8-sig" if allow_bom else "utf-8")
    except UnicodeDecodeError:
        raise CsvProblem("invalid_encoding", 415) from None
    review = kind == "reviews_csv"
    required = (
        {"external_review_id", "product_external_id", "review_text", "rating"}
        if review
        else {"external_ticket_id", "product_external_id", "ticket_text"}
    )
    optional = {"reviewed_at", "source"} if review else {"order_reference", "created_at"}
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        header = next(reader, [])
        if not required <= set(header) <= required | optional or len(set(header)) != len(header):
            raise CsvProblem("invalid_columns")
        rows: list[dict[str, str] | None] = []
        for values in reader:
            if len(rows) == MAX_ROWS:
                raise CsvProblem("too_many_rows", 413)
            rows.append(
                dict(zip(header, values, strict=True)) if len(values) == len(header) else None
            )
        if not rows:
            raise CsvProblem("empty_csv")
        return rows
    except csv.Error:
        raise CsvProblem("malformed_csv") from None


def source_identifier(value: str, code: str) -> str:
    result = value.strip()
    if not fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", result):
        raise CsvProblem(code)
    return result


def optional_text(value: str | None, code: str) -> str | None:
    value = (value or "").strip()
    if len(value) > 128 or any(not char.isprintable() for char in value):
        raise CsvProblem(code)
    return value or None


def timestamp(value: str | None) -> datetime | None:
    if not value or not value.strip():
        return None
    try:
        clean = value.strip()
        if clean.endswith("Z"):
            clean = clean[:-1] + "+00:00"
        result = datetime.fromisoformat(clean)
        if result.utcoffset() is None:
            raise ValueError
        return result.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise CsvProblem("invalid_timestamp") from None


@dataclass(frozen=True)
class SourceRow:
    source_id: str
    product_external_id: str
    raw_text: str
    timestamp: datetime | None
    rating: int | None = None
    detail: str | None = None


def normalize(row: dict[str, str] | None, kind: str) -> SourceRow:
    if row is None:
        raise CsvProblem("wrong_column_count")
    review = kind == "reviews_csv"
    source_id = source_identifier(
        row["external_review_id" if review else "external_ticket_id"], "invalid_source_id"
    )
    product = source_identifier(row["product_external_id"], "invalid_product_id")
    raw = row["review_text" if review else "ticket_text"]
    if not raw.strip() or len(raw) > MAX_TEXT:
        raise CsvProblem("invalid_text")
    rating = row["rating"].strip() if review else None
    if review and rating not in {"1", "2", "3", "4", "5"}:
        raise CsvProblem("invalid_rating")
    return SourceRow(
        source_id,
        product,
        raw,
        timestamp(row.get("reviewed_at" if review else "created_at")),
        int(rating) if rating is not None else None,
        optional_text(row.get("source" if review else "order_reference"), "invalid_optional_field"),
    )
