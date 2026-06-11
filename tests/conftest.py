"""Shared fixtures for offline and sandbox tests."""

from __future__ import annotations

from typing import cast

import niquests
import pytest

import tochka_client as tochka

from .fakes import FakeAsyncSession


@pytest.fixture
def fake_session() -> FakeAsyncSession:
    return FakeAsyncSession()


@pytest.fixture
def client(fake_session: FakeAsyncSession) -> tochka.TochkaClient:
    return tochka.TochkaClient(token="test-token", sandbox=True, session=cast(niquests.AsyncSession, fake_session))


@pytest.fixture
def sandbox_client() -> tochka.TochkaClient:
    return tochka.TochkaClient(token="sandbox.jwt.token", sandbox=True)
