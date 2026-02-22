"""Testy connect() — jeden import, zero boilerplate'u."""

from unittest.mock import patch, MagicMock

import pytest

from bdos import connect, BdosContext
from bdos.core.registry import Account


@pytest.fixture
def mock_registry():
    """Mock Registry z jednym kontem."""
    mock_reg = MagicMock()
    mock_reg.get.return_value = Account(
        alias="test-konto",
        name="Test Account",
        id="123-456-7890",
        currency="PLN",
        configured=True,
    )
    mock_reg.credentials = MagicMock(
        client_id="id", client_secret="secret",
        refresh_token="token", developer_token="dev",
        mcc_id=None,
    )
    return mock_reg


@patch("bdos.core.client._GoogleAdsClient")
@patch("bdos.engine.query_engine.check_api_version")
@patch("bdos.Registry")
def test_connect_returns_context(mock_reg_cls, mock_check, mock_bdos_client, mock_registry):
    """connect() zwraca BdosContext ze wszystkimi polami."""
    mock_reg_cls.return_value = mock_registry
    mock_bdos_client.load_from_dict.return_value = MagicMock()

    ctx = connect("test-konto")

    assert isinstance(ctx, BdosContext)
    assert ctx.account.alias == "test-konto"
    assert ctx.client is not None
    assert ctx.engine is not None
    assert ctx.store is not None
    assert ctx.account_learner is not None
    assert ctx.core_learner is not None
    assert ctx.reg is not None
    assert ctx.customer_id == "1234567890"


@patch("bdos.Registry")
def test_connect_invalid_alias(mock_reg_cls):
    """connect() z nieistniejącym aliasem → KeyError."""
    mock_reg = MagicMock()
    mock_reg.get.side_effect = KeyError("Konto 'xyz' nie istnieje.")
    mock_reg_cls.return_value = mock_reg

    with pytest.raises(KeyError, match="xyz"):
        connect("xyz")


@patch("bdos.core.client._GoogleAdsClient")
@patch("bdos.engine.query_engine.check_api_version")
@patch("bdos.Registry")
def test_connect_customer_id(mock_reg_cls, mock_check, mock_bdos_client, mock_registry):
    """customer_id = acc.id bez myślników."""
    mock_reg_cls.return_value = mock_registry
    mock_bdos_client.load_from_dict.return_value = MagicMock()

    ctx = connect("test-konto")
    assert "-" not in ctx.customer_id
    assert ctx.customer_id == "1234567890"
