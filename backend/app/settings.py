from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, StringConstraints, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z_][a-zA-Z0-9_]{0,62}$")]
Host = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}$")]
Port = Annotated[int, Field(ge=1, le=65535)]


class QueueSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="REVIEWIQ_", hide_input_in_errors=True)

    redis_host: Host = "localhost"
    redis_port: Port = 6379
    queue_name: Identifier = "reviewiq"
    check_timeout_seconds: Annotated[int, Field(ge=2, le=5)] = 2


class Settings(QueueSettings):
    postgres_host: Host = "localhost"
    postgres_port: Port = 5432
    postgres_user: Identifier = "reviewiq"
    postgres_db: Identifier = "reviewiq"
    postgres_password: SecretStr
    jwt_secret: SecretStr | None = None
    jwt_ttl_seconds: Annotated[int, Field(ge=60, le=1800)] = 900
    upload_dir: Path = Path("uploads")
    csv_allow_bom: bool = True

    @field_validator("jwt_secret")
    @classmethod
    def require_signing_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            key = value.get_secret_value()
            if key == "":
                return None
            if len(key.encode()) < 32 or not key.strip():
                raise ValueError("Supply an independent signing key of at least 32 bytes")
        return value

    @field_validator("postgres_password")
    @classmethod
    def require_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("PostgreSQL password is required")
        return value
