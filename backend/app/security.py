from datetime import datetime, timedelta, timezone
from functools import lru_cache
from secrets import token_hex
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException
from pydantic import SecretStr

ISSUER = "reviewiq"
AUDIENCE = "reviewiq-api"
PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return PASSWORD_HASHER.hash(token_hex(32))


def verify_password(stored: str, supplied: SecretStr) -> bool:
    try:
        return PASSWORD_HASHER.verify(stored, supplied.get_secret_value())
    except (VerificationError, InvalidHashError):
        return False


def issue_token(user_id: UUID, key: str, ttl: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(seconds=ttl),
            "jti": str(uuid4()),
        },
        key,
        algorithm="HS256",
    )


def token_subject(token: str, key: str) -> UUID:
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["sub", "iss", "aud", "iat", "nbf", "exp", "jti"]},
        )
        UUID(claims["jti"])
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"}) from None
