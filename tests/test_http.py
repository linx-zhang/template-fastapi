import httpx
import pytest

from app.core.config import Settings
from app.core.http import OutboundHttp, OutboundTimeout, OutboundUnavailable


def _settings() -> Settings:
    return Settings()


async def test_outbound_http_returns_response():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["user-agent"] == "template-fastapi"
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    http = OutboundHttp(_settings(), client=client)
    try:
        response = await http.get("https://example.test/health")
    finally:
        await client.aclose()
    assert response.status_code == 200
    assert response.json() == {"ok": True}


async def test_outbound_http_maps_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    http = OutboundHttp(_settings(), client=client)
    try:
        with pytest.raises(OutboundTimeout):
            await http.get("https://example.test/slow")
    finally:
        await client.aclose()


async def test_outbound_http_maps_connection_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    http = OutboundHttp(_settings(), client=client)
    try:
        with pytest.raises(OutboundUnavailable):
            await http.post("https://example.test/ocr")
    finally:
        await client.aclose()
