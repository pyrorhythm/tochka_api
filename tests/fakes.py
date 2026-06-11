"""Network-free doubles for the niquests AsyncSession."""

from __future__ import annotations

from typing import Any


class FakeResponse:
    def __init__(self, status_code: int, payload: Any = None, content: bytes = b"") -> None:
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._payload = payload
        self.content = content
        self.text = "" if payload is None else str(payload)

    def json(self) -> Any:
        if self._payload is None:
            raise ValueError("no json body")
        return self._payload


class FakeAsyncSession:
    """Records requests and replays queued responses, no network involved."""

    def __init__(self) -> None:
        self.headers: dict[str, str] = {}
        self.calls: list[dict[str, Any]] = []
        self._queue: list[FakeResponse] = []
        self.closed = False

    def enqueue(self, response: FakeResponse) -> None:
        self._queue.append(response)

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: Any = None,
        headers: Any = None,
        json: Any = None,
        timeout: Any = None,
    ) -> FakeResponse:
        self.calls.append({"method": method, "url": url, "params": params, "headers": headers, "json": json})
        return self._queue.pop(0)

    @property
    def last(self) -> dict[str, Any]:
        return self.calls[-1]

    async def close(self) -> None:
        self.closed = True
