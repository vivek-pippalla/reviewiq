from threading import BoundedSemaphore
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Product, User
from app.repositories import audit_product, product_for_update, user_by_email
from app.schemas import Login, ProductCreate, ProductPatch
from app.security import dummy_hash, verify_password

password_slots = BoundedSemaphore(2)


def authenticate(db: Session, data: Login) -> User:
    user = user_by_email(db, data.email.lower())
    if not password_slots.acquire(blocking=False):
        raise HTTPException(429, headers={"Retry-After": "1"})
    try:
        valid = verify_password(user.password_hash if user else dummy_hash(), data.password)
    finally:
        password_slots.release()
    if not valid or user is None or not user.is_active:
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})
    return user


def require_admin(user: User) -> User:
    if user.role != "admin" or not user.is_active:
        raise HTTPException(403)
    return user


def save_product(
    db: Session, user: User, product: Product, request_id: str, event: str, fields: list[str]
) -> Product:
    try:
        db.flush()
        audit_product(db, user.id, product.id, request_id, event, fields)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint == "products_external_id":
            raise HTTPException(409) from None
        raise
    return product


def create_product(db: Session, user: User, data: ProductCreate, request_id: str) -> Product:
    require_admin(user)
    product = Product(**data.model_dump())
    db.add(product)
    return save_product(
        db, user, product, request_id, "product.created", sorted(data.model_fields_set)
    )


def update_product(
    db: Session, user: User, product_id: UUID, data: ProductPatch, request_id: str
) -> Product:
    require_admin(user)
    product = product_for_update(db, product_id)
    if product is None:
        raise HTTPException(404)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(product, key, value)
    return save_product(db, user, product, request_id, "product.updated", sorted(changes))
