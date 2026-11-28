from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent, Product, User


def user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def product_page(db: Session, cursor: UUID | None, limit: int) -> list[Product]:
    stmt = select(Product).order_by(Product.id).limit(limit)
    if cursor is not None:
        stmt = stmt.where(Product.id > cursor)
    return list(db.scalars(stmt))


def product_for_update(db: Session, product_id: UUID) -> Product | None:
    return db.scalar(select(Product).where(Product.id == product_id).with_for_update())


def audit_product(
    db: Session,
    actor_id: UUID,
    product_id: UUID,
    request_id: str,
    event_type: str,
    changed_fields: list[str],
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor_id,
            entity_id=product_id,
            entity_type="product",
            event_type=event_type,
            request_id=request_id,
            metadata_json={"changed_fields": changed_fields},
        )
    )
