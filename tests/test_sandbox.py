from __future__ import annotations

import pytest

import tochka_client as tochka
from tochka_client import models

pytestmark = pytest.mark.sandbox


async def test_get_customers_list(sandbox_client: tochka.TochkaClient) -> None:
    async with sandbox_client as client:
        result = await client.open_banking.get_customers_list()
    assert isinstance(result, models.CustomerListResponseModel)


async def test_get_accounts_list(sandbox_client: tochka.TochkaClient) -> None:
    async with sandbox_client as client:
        result = await client.open_banking.get_accounts_list()
    assert isinstance(result, models.ApplicationOpenBankingModelsExternalModelsAccountListResponseModel)


async def test_get_balances_list(sandbox_client: tochka.TochkaClient) -> None:
    async with sandbox_client as client:
        result = await client.open_banking.get_balances_list()
    assert isinstance(result, models.BalanceListResponseModel)


async def test_account_detail_follows_from_list(sandbox_client: tochka.TochkaClient) -> None:
    async with sandbox_client as client:
        accounts = await client.open_banking.get_accounts_list()
        items = accounts.data.account
        if not items:
            pytest.skip("sandbox returned no accounts")
        account_id = items[0].account_id
        detail = await client.open_banking.get_account_info(account_id=account_id)
    assert isinstance(detail, models.AccountResponseModel)
