"""Administrator-only, read-only browsing of append-only audit events."""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

from app.routes import DB, Admin

router = APIRouter(prefix="/api/v1/audit")
SAFE_METADATA_KEYS = {
    "job_id",
    "suite",
    "case_count",
    "gate_passed",
    "duration_ms",
    "attempt_in_cycle",
    "batch_limit",
    "indexed_count",
    "error_code",
}


class AuditEventView(BaseModel):
    id: UUID
    actor_id: UUID | None
    actor: str | None
    action: str
    occurred_at: datetime
    entity_type: str
    entity_id: UUID
    request_id: str
    metadata: dict[str, Any]


class AuditEventPage(BaseModel):
    items: list[AuditEventView]
    next_cursor: UUID | None


@router.get("/events", response_model=AuditEventPage)
def list_audit_events(
    db: DB,
    user: Admin,
    cursor: UUID | None = None,
    limit: int = Query(50, ge=1, le=100),
    action: str | None = Query(None, min_length=1, max_length=64),
    entity_type: str | None = Query(None, min_length=1, max_length=64),
    entity_id: UUID | None = None,
    actor_id: UUID | None = None,
) -> AuditEventPage:
    if (
        cursor is not None
        and db.execute(text("SELECT id FROM audit_events WHERE id=:id"), {"id": cursor}).first()
        is None
    ):
        raise HTTPException(422, detail="invalid_cursor")
    rows = (
        db.execute(
            text("""
        SELECT a.id,a.actor_id,u.email AS actor,a.event_type,a.entity_type,a.entity_id,
          a.request_id,a.occurred_at,a.metadata_json
        FROM audit_events a LEFT JOIN users u ON u.id=a.actor_id
        WHERE (CAST(:action AS varchar) IS NULL OR a.event_type=:action)
          AND (CAST(:entity_type AS varchar) IS NULL OR a.entity_type=:entity_type)
          AND (CAST(:entity_id AS uuid) IS NULL OR a.entity_id=:entity_id)
          AND (CAST(:actor_id AS uuid) IS NULL OR a.actor_id=:actor_id)
          AND (CAST(:cursor AS uuid) IS NULL OR (a.occurred_at,a.id) <
            (SELECT occurred_at,id FROM audit_events WHERE id=:cursor))
        ORDER BY a.occurred_at DESC,a.id DESC LIMIT :limit
    """),
            {
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "actor_id": actor_id,
                "cursor": cursor,
                "limit": limit + 1,
            },
        )
        .mappings()
        .all()
    )
    safe_rows = []
    for row in rows[:limit]:
        raw = row["metadata_json"] or {}
        safe_metadata = {
            key: value
            for key, value in raw.items()
            if key in SAFE_METADATA_KEYS
            and isinstance(value, (str, int, float, bool))
            and (not isinstance(value, str) or len(value) <= 128)
        }
        safe_rows.append(
            AuditEventView(
                id=row["id"],
                actor_id=row["actor_id"],
                actor=row["actor"],
                action=row["event_type"],
                occurred_at=row["occurred_at"],
                entity_type=row["entity_type"],
                entity_id=row["entity_id"],
                request_id=row["request_id"],
                metadata=safe_metadata,
            )
        )
    return AuditEventPage(
        items=safe_rows, next_cursor=safe_rows[-1].id if len(rows) > limit and safe_rows else None
    )
