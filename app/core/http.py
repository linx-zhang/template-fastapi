import httpx

from app.core.config import Settings


class OutboundError(Exception):
    """Base error for calls this application makes to another HTTP service."""


class OutboundTimeout(OutboundError):
    pass


class OutboundUnavailable(OutboundError):
    pass


class OutboundHttp:
    """Shared async client for outbound HTTP. Business code should use this instead of creating clients."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout_seconds),
            follow_redirects=False,
            headers={"User-Agent": "template-fastapi"},
        )

    async def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        headers = httpx.Headers(kwargs.pop("headers", None))
        headers.setdefault("User-Agent", "template-fastapi")
        try:
            return await self._client.request(method, url, headers=headers, **kwargs)
        except httpx.TimeoutException as exc:
            raise OutboundTimeout(f"Timed out calling {url}") from exc
        except httpx.HTTPError as exc:
            raise OutboundUnavailable(f"Could not call {url}") from exc

    async def get(self, url: str, **kwargs) -> httpx.Response:
        return await self.request("GET", url, **kwargs)

    async def post(self, url: str, **kwargs) -> httpx.Response:
        return await self.request("POST", url, **kwargs)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()
