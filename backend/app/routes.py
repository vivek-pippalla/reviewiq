from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.repositories import product_page
from app.schemas import (
    Login,
    ProductCreate,
    ProductPage,
    ProductPatch,
    ProductView,
    Token,
    UserView,
)
from app.security import issue_token, token_subject
from app.sentiment import OverallSentimentService
from app.services import authenticate, create_product, require_admin, update_product
from app.settings import Settings

router = APIRouter(prefix="/api/v1")
DB = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)
LOGIN_LIMIT = 10
LOGIN_WINDOW_SECONDS = 60


def signing_key(request: Request) -> str:
    config: Settings = request.app.state.settings
    if config.jwt_secret is None:
        raise HTTPException(503)
    return config.jwt_secret.get_secret_value()


def throttle_login(request: Request) -> None:
    redis: Redis = request.app.state.login_redis
    host = request.client.host if request.client else "unknown"
    key = "reviewiq:login:" + sha256(host.encode()).hexdigest()
    try:
        with redis.pipeline() as pipe:
            pipe.incr(key)
            pipe.expire(key, LOGIN_WINDOW_SECONDS, nx=True)
            # redis-py's synchronous Pipeline.execute has no type annotation.
            hits, _ = pipe.execute()  # type: ignore[no-untyped-call]
    except RedisError:
        raise HTTPException(503) from None
    if int(hits) > LOGIN_LIMIT:
        raise HTTPException(429, headers={"Retry-After": str(LOGIN_WINDOW_SECONDS)})


def current_user(
    request: Request,
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, token_subject(credentials.credentials, signing_key(request)))
    if user is None:
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})
    if not user.is_active:
        raise HTTPException(403)
    return user


Authenticated = Annotated[User, Depends(current_user)]


def admin_user(user: Authenticated) -> User:
    return require_admin(user)


def get_sentiment_service(request: Request) -> OverallSentimentService:
    """FastAPI dependency returning the lazily initialized `OverallSentimentService`."""
    service = getattr(request.app.state, "sentiment_service", None)
    if isinstance(service, OverallSentimentService):
        return service
    settings: Settings = request.app.state.settings
    service = OverallSentimentService.from_settings(settings)
    request.app.state.sentiment_service = service
    return service


Admin = Annotated[User, Depends(admin_user)]


@router.post("/auth/login")
def login(request: Request, response: Response, data: Login, db: DB) -> Token:
    key = signing_key(request)
    throttle_login(request)
    user = authenticate(db, data)
    settings: Settings = request.app.state.settings
    ttl = settings.jwt_ttl_seconds
    response.headers["Cache-Control"] = "no-store"
    return Token(access_token=issue_token(user.id, key, ttl), expires_in=ttl)


@router.get("/auth/me")
def me(user: Authenticated) -> UserView:
    return UserView.model_validate(user)


@router.get("/products")
def products(
    db: DB,
    user: Authenticated,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ProductPage:
    rows = product_page(db, cursor, limit + 1)
    return ProductPage(
        items=[ProductView.model_validate(row) for row in rows[:limit]],
        next_cursor=rows[limit - 1].id if len(rows) > limit else None,
    )


@router.post("/products", status_code=201)
def add_product(request: Request, db: DB, user: Admin, data: ProductCreate) -> ProductView:
    return ProductView.model_validate(create_product(db, user, data, request.state.request_id))


@router.patch("/products/{product_id}")
def patch_product(
    request: Request, db: DB, user: Admin, product_id: UUID, data: ProductPatch
) -> ProductView:
    return ProductView.model_validate(
        update_product(db, user, product_id, data, request.state.request_id)
    )
