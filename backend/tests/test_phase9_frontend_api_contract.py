from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from frontend.api_client import ApiClient  # noqa: E402
from frontend.api_client.schemas import DecisionDTO, HealthDTO  # noqa: E402

from app.main import create_app  # noqa: E402


def test_decision_contract_uses_action_identity():
    from uuid import uuid4

    payload = dict(
        action_id=str(uuid4()), revision=2, decision="approve", reason=None, text_hash="a" * 64
    )
    decision = DecisionDTO.model_validate(payload)
    assert str(decision.action_id) == payload["action_id"]
    assert decision.revision == 2


class FastApiBridge(httpx.BaseTransport):
    """Call a real FastAPI ASGI app without its external-service lifespan."""

    def __init__(self, app: object) -> None:
        self.app = app

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        async def send() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                timeout=5,
            ) as async_client:
                response = await async_client.request(
                    request.method,
                    str(request.url),
                    headers=request.headers,
                    content=request.content,
                )
                return httpx.Response(
                    response.status_code,
                    headers=response.headers,
                    content=response.content,
                    request=request,
                )

        return asyncio.run(send())


def test_client_decodes_real_fastapi_health_and_checks_existing_contracts() -> None:
    app = create_app()
    with ApiClient("http://reviewiq.test", http_transport=FastApiBridge(app)) as api:
        response = api.get("/health/live", HealthDTO)
    assert response.status == "ok"
    paths = app.openapi()["paths"]
    assert "/api/v1/analytics/overview" in paths
    assert "/api/v1/tickets/{id}/drafts/{action_id}/decision" in paths
    assert set(paths["/api/v1/audit/events"]) == {"get"}
