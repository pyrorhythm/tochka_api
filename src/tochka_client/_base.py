from __future__ import annotations

from typing import Any, Literal, TypeVar, overload

import niquests
from pydantic import BaseModel

from ._aliases import patch_validation_aliases
from .exceptions import TochkaAPIError

T = TypeVar("T", bound=BaseModel)

PROD_BASE_URL = "https://enter.tochka.com/uapi"
SANDBOX_BASE_URL = "https://enter.tochka.com/sandbox/v2"


class Transport:
    """Holds the async HTTP session and turns typed calls into requests."""

    def __init__(
        self,
        token: str,
        *,
        sandbox: bool = False,
        base_url: str | None = None,
        session: niquests.AsyncSession | None = None,
        timeout: float | None = 30.0,
    ) -> None:
        patch_validation_aliases()
        self.base_url = (base_url or (SANDBOX_BASE_URL if sandbox else PROD_BASE_URL)).rstrip("/")
        self.timeout = timeout
        self._session = session or niquests.AsyncSession()
        self._session.headers["Authorization"] = f"Bearer {token}"
        self._session.headers["Accept"] = "application/json"

    @overload
    async def request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        headers: dict[str, Any] | None = None,
        body: BaseModel | None = None,
        response_model: Literal[None] = None,
    ) -> bytes | None: ...

    @overload
    async def request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        headers: dict[str, Any] | None = None,
        body: BaseModel | None = None,
        response_model: type[T] = ...,
    ) -> T: ...

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        headers: dict[str, Any] | None = None,
        body: BaseModel | None = None,
        response_model: type[T] | None = None,
    ) -> T | bytes | None:
        params = {k: v for k, v in (query or {}).items() if v is not None}
        sent_headers = {k: v for k, v in (headers or {}).items() if v is not None}
        json_body = body.model_dump(by_alias=True, exclude_none=True, mode="json") if body is not None else None

        resp = await self._session.request(
            method,
            self.base_url + path,
            params=params or None,
            headers=sent_headers or None,
            json=json_body,
            timeout=self.timeout,
        )

        if not resp.ok:
            try:
                detail: Any = resp.json()
            except Exception:
                detail = resp.text
            raise TochkaAPIError.from_response(resp.status_code or 500, detail)

        if response_model is None:
            return resp.content
        return response_model.model_validate(resp.json())

    async def close(self) -> None:
        await self._session.close()


class ServiceBase:
    """Mixin base: every service group shares one transport."""

    def __init__(self, transport: Transport) -> None:
        self._transport = transport
        self._request = self._transport.request
