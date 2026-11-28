from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, model_validator
from typing_extensions import Self

Role = Literal["admin", "analyst", "support"]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=254, pattern=r"^[^\s@\x00]+@[^\s@\x00]+\.[^\s@\x00]+$"
    ),
]
ProductName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]+$"),
]
Category = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00]+$"),
]
Description = Annotated[str, StringConstraints(max_length=2000, pattern=r"^[^\x00]*$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Login(Input):
    email: Email
    password: SecretStr = Field(min_length=1, max_length=1024)


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    role: Role


class ProductCreate(Input):
    external_product_id: Annotated[
        str, StringConstraints(strip_whitespace=True, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")
    ]
    name: ProductName
    category: Category | None = None
    description: Description | None = None


class ProductPatch(Input):
    name: ProductName | None = None
    category: Category | None = None
    description: Description | None = None

    @model_validator(mode="after")
    def validate_update(self) -> Self:
        if not self.model_fields_set or ("name" in self.model_fields_set and self.name is None):
            raise ValueError("Supply at least one field and a non-null name when changing it")
        return self


class ProductView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    external_product_id: str
    name: str
    category: str | None
    description: str | None


class ProductPage(BaseModel):
    items: list[ProductView]
    next_cursor: UUID | None
