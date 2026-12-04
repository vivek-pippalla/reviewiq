"""Small, per-session HTTP client; it never logs credentials or response bodies."""

from __future__ import annotations

from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from frontend.api_client import schemas

T = TypeVar("T", bound=BaseModel)
API_PREFIX = "/api/v1/"
DEFAULT_TIMEOUT_SECONDS = 120.0


class ApiError(Exception):
    def __init__(
        self, status_code: int, code: str, request_id: str | None = None
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.request_id = request_id


class ApiTransportError(Exception):
    """Connection/timeout error with no URL, token, or raw request content."""


class ApiClient:
    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        http_transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self._token = token
        self._http = httpx.Client(
            timeout=timeout, follow_redirects=False, transport=http_transport
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> ApiClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        response_model: type[T] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        authenticated: bool = True,
    ) -> T | dict[str, Any]:
        request_headers = dict(headers or {})
        if authenticated and self._token:
            request_headers["Authorization"] = f"Bearer {self._token}"
        target = self.base_url + path.lstrip("/")
        query_params = (
            {key: value for key, value in params.items() if value is not None}
            if params is not None
            else None
        )
        try:
            response = self._http.request(
                method,
                target,
                params=query_params,
                json=json_body,
                data=data,
                files=files,
                headers=request_headers,
            )
        except httpx.RequestError:
            raise ApiTransportError("FastAPI could not be reached.") from None
        try:
            payload = response.json() if response.content else {}
        except ValueError:
            payload = {}
        if response.is_error:
            body = payload if isinstance(payload, dict) else {}
            detail = body.get("detail")
            code = body.get("code") or (detail if isinstance(detail, str) else None)
            raise ApiError(
                response.status_code,
                str(code or f"http_{response.status_code}"),
                body.get("request_id") or response.headers.get("X-Request-ID"),
            )
        if response_model is None:
            return payload if isinstance(payload, dict) else {}
        try:
            return response_model.model_validate(payload)
        except (ValidationError, TypeError):
            raise ApiError(
                response.status_code,
                "invalid_api_response",
                response.headers.get("X-Request-ID"),
            ) from None

    def get(self, path: str, model: type[T], params: dict[str, Any] | None = None) -> T:
        return self._request("GET", path, response_model=model, params=params)  # type: ignore[return-value]

    def post(
        self,
        path: str,
        model: type[T],
        body: dict[str, Any] | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> T:
        return self._request(
            "POST", path, response_model=model, json_body=body, headers=headers
        )  # type: ignore[return-value]

    def patch(self, path: str, model: type[T], body: dict[str, Any]) -> T:
        return self._request("PATCH", path, response_model=model, json_body=body)  # type: ignore[return-value]

    def post_form(
        self,
        path: str,
        model: type[T],
        data: dict[str, Any],
        files: dict[str, Any],
    ) -> T:
        return self._request("POST", path, response_model=model, data=data, files=files)  # type: ignore[return-value]

    def post_raw(
        self,
        path: str,
        body: dict[str, Any] | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        return self._request("POST", path, json_body=body, headers=headers)  # type: ignore[return-value]

    def post_form_raw(
        self, path: str, data: dict[str, Any], files: dict[str, Any]
    ) -> dict[str, Any]:
        return self._request("POST", path, data=data, files=files)  # type: ignore[return-value]

    def raw_get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        authenticated: bool = True,
    ) -> dict[str, Any]:
        return self._request("GET", path, params=params, authenticated=authenticated)  # type: ignore[return-value]

    @staticmethod
    def api_path(path: str) -> str:
        return API_PREFIX + path.lstrip("/")


def login(base_url: str, email: str, password: str) -> schemas.TokenDTO:
    with ApiClient(base_url) as client:
        return client._request(
            "POST",
            API_PREFIX + "auth/login",
            response_model=schemas.TokenDTO,
            json_body={"email": email, "password": password},
            authenticated=False,
        )  # type: ignore[return-value]
