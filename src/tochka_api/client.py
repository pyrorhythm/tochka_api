from __future__ import annotations

import niquests

from ._base import Transport
from .mixins import (
    AcquiringMixin,
    ConsentMixin,
    InvoiceMixin,
    OpenBankingMixin,
    PaymentMixin,
    SBPMixin,
    WebhookMixin,
)


class TochkaClient:
    """Entry point for the Tochka Bank API.

    Services are exposed as namespaces::

        async with TochkaClient(token="...") as client:
            await client.open_banking.get_accounts_list()
            await client.acquiring.create_payment_operation(data=...)
    """

    def __init__(
        self,
        token: str,
        *,
        sandbox: bool = False,
        base_url: str | None = None,
        session: niquests.AsyncSession | None = None,
        timeout: float | None = 30.0,
    ) -> None:
        self._transport = Transport(
            token,
            sandbox=sandbox,
            base_url=base_url,
            session=session,
            timeout=timeout,
        )
        self.acquiring = AcquiringMixin(self._transport)
        self.consent = ConsentMixin(self._transport)
        self.invoice = InvoiceMixin(self._transport)
        self.open_banking = OpenBankingMixin(self._transport)
        self.payment = PaymentMixin(self._transport)
        self.sbp = SBPMixin(self._transport)
        self.webhook = WebhookMixin(self._transport)

    @property
    def base_url(self) -> str:
        return self._transport.base_url

    async def close(self) -> None:
        await self._transport.close()

    async def __aenter__(self) -> TochkaClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()
