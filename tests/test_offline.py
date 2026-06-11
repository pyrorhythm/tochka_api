"""Deterministic tests: no network, a fake session records what would be sent.

These lock the request-building contract (URL, query/header mapping, body envelope,
error handling) and the response alias patch that lets generated models parse real
API JSON. Each asserts WHY the behavior matters, not just that a call returns.
"""

from __future__ import annotations

from typing import Any, cast

import niquests
import pytest

import tochka_client as tochka
from tochka_client import models

from .fakes import FakeAsyncSession, FakeResponse

LIST_ENVELOPE: dict[str, Any] = {"Data": {"Operation": []}, "Links": {"self": "http://x"}, "Meta": {"totalPages": 7}}


async def test_query_kwargs_map_to_wire_names_and_drop_none(
    client: tochka.TochkaClient, fake_session: FakeAsyncSession
) -> None:
    # Callers pass pythonic kwargs; the bank expects camelCase query keys, and unset
    # optional params must not be sent (they would otherwise narrow the result set).
    fake_session.enqueue(FakeResponse(200, LIST_ENVELOPE))
    await client.acquiring.get_payment_operation_list(customer_code="304", page=2)
    assert fake_session.last["params"] == {"customerCode": "304", "page": 2}


async def test_path_params_are_substituted(client: tochka.TochkaClient, fake_session: FakeAsyncSession) -> None:
    fake_session.enqueue(FakeResponse(200, LIST_ENVELOPE))
    await client.acquiring.get_payment_operation_info(operation_id="abc-123")
    assert fake_session.last["url"].endswith("/acquiring/v1.0/payments/abc-123")


async def test_header_param_uses_wire_name(client: tochka.TochkaClient, fake_session: FakeAsyncSession) -> None:
    # consent passes customer-code as a header, not a query param.
    fake_session.enqueue(
        FakeResponse(200, {"Data": {"Consent": []}, "Links": {"self": "http://x"}, "Meta": {"totalPages": 1}})
    )
    await client.consent.get_all_consents_list(customer_code="304")
    assert fake_session.last["headers"] == {"customer-code": "304"}


async def test_request_body_is_wrapped_in_data_envelope(
    client: tochka.TochkaClient, fake_session: FakeAsyncSession
) -> None:
    # The bank wraps every payload under a capital "Data" key; the typed request model
    # must serialize to that shape or the API rejects it.
    inner = models.AcquiringCreatePaymentOperationRequestModel(
        customer_code="304000000",
        amount=100.0,
        purpose="test",
        payment_mode=[models.AcquiringPaymentMode.SBP],
    )
    payload = models.AcquiringCreatePaymentOperationRequestDataModel(data=inner)
    response_data = {
        "purpose": "test",
        "amount": 100.0,
        "operationId": "op-1",
        "paymentLink": "http://pay",
        "paymentMode": ["sbp"],
    }
    fake_session.enqueue(
        FakeResponse(200, {"Data": response_data, "Links": {"self": "http://x"}, "Meta": {"totalPages": 1}})
    )
    await client.acquiring.create_payment_operation(data=payload)
    assert "Data" in fake_session.last["json"]
    assert fake_session.last["json"]["Data"]["customerCode"] == "304000000"


async def test_file_endpoint_returns_raw_bytes(client: tochka.TochkaClient, fake_session: FakeAsyncSession) -> None:
    fake_session.enqueue(FakeResponse(200, None, content=b"%PDF-1.4"))
    result = await client.invoice.get_invoice(customer_code="304", document_id="d1")
    assert result == b"%PDF-1.4"


async def test_non_2xx_raises_typed_error(client: tochka.TochkaClient, fake_session: FakeAsyncSession) -> None:
    fake_session.enqueue(FakeResponse(404, {"Errors": [{"code": "NOT_FOUND", "message": "no such payment"}]}))
    with pytest.raises(tochka.TochkaAPIError) as exc:
        await client.payment.get_payment_status(request_id="missing")
    assert exc.value.status_code == 404
    assert exc.value.code == "NOT_FOUND"


async def test_response_parses_capitalized_envelope(
    client: tochka.TochkaClient, fake_session: FakeAsyncSession
) -> None:
    # The alias patch is what makes this work: generated models carry only a
    # serialization_alias, so without the patch model_validate rejects "Data"/"Meta".
    fake_session.enqueue(FakeResponse(200, LIST_ENVELOPE))
    result = await client.acquiring.get_payment_operation_list(customer_code="304")
    assert isinstance(result, models.AcquiringGetPaymentOperationListResponseDataModel)
    assert result.meta.total_pages == 7


def test_sandbox_and_prod_base_urls_differ() -> None:
    assert tochka.TochkaClient(token="t", sandbox=True).base_url == tochka.SANDBOX_BASE_URL
    assert tochka.TochkaClient(token="t").base_url == tochka.PROD_BASE_URL


async def test_context_manager_closes_session(fake_session: FakeAsyncSession) -> None:
    session = cast(niquests.AsyncSession, fake_session)
    async with tochka.TochkaClient(token="t", sandbox=True, session=session):
        pass
    assert fake_session.closed
