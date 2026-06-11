from __future__ import annotations

from typing import Any


class TochkaError(Exception):
    """Base error for every failure raised by the client."""


class TochkaAPIError(TochkaError):
    """Raised when the Tochka API returns a non-2xx response."""

    def __init__(
        self,
        status_code: int,
        message: str,
        *,
        code: str | None = None,
        payload: Any = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.payload = payload
        prefix = f"[{status_code}]"
        if code:
            prefix += f" {code}"
        super().__init__(f"{prefix} {message}")

    @classmethod
    def from_response(cls, status_code: int, body: Any) -> TochkaAPIError:
        code: str | None = None
        message = "request failed"
        if isinstance(body, dict):
            errors = body.get("Errors") or body.get("errors")
            if isinstance(errors, list) and errors:
                first = errors[0]
                if isinstance(first, dict):
                    code = first.get("code") or first.get("errorCode")
                    message = first.get("message") or first.get("detail") or message
            elif isinstance(body.get("message"), str):
                message = body["message"]
        elif isinstance(body, str) and body:
            message = body
        return cls(status_code, message, code=code, payload=body)
