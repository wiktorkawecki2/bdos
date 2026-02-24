"""Testy _extract_campaign_ids — error paths przy lookup kampanii."""

import logging

import pytest
from unittest.mock import MagicMock, patch, PropertyMock

from bdos.core.client import AdsClient


@pytest.fixture
def mock_client():
    """AdsClient z mockowanymi zależnościami."""
    c = MagicMock(spec=AdsClient)
    c._extract_campaign_ids = AdsClient._extract_campaign_ids.__get__(c)
    c.account = MagicMock()
    c.account.id = "1234567890"
    return c


def _make_op(text: str):
    """Tworzy mock operacji z __str__ zwracającym podany tekst."""
    op = MagicMock()
    op.__str__ = lambda self: text
    op._pb.HasField.side_effect = ValueError("no such field")
    return op


class TestExtractCampaignIdsDirect:
    """Testy bezpośredniego wyciągania campaign ID (bez lookup)."""

    def test_direct_campaign_id(self, mock_client):
        op = _make_op("customers/123/campaigns/456")
        result = mock_client._extract_campaign_ids([op])
        assert "456" in result

    def test_campaign_criteria(self, mock_client):
        op = _make_op("customers/123/campaignCriteria/789~111")
        result = mock_client._extract_campaign_ids([op])
        assert "789" in result


class TestBudgetLookupErrors:
    """Budget lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_budget_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("customers/123/campaignBudgets/999")
        mock_client.query.side_effect = RuntimeError("API error")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()  # brak campaign ID
        assert any("Budget lookup failed" in r.message for r in caplog.records)

    def test_budget_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("customers/123/campaignBudgets/999")
        mock_client.query.side_effect = Exception("unexpected")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestAdGroupLookupErrors:
    """Ad group lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_adgroup_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("customers/123/adGroups/555")
        mock_client.query.side_effect = RuntimeError("timeout")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()
        assert any("Ad group lookup failed" in r.message for r in caplog.records)

    def test_adgroup_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("customers/123/adGroupAds/555~777")
        mock_client.query.side_effect = Exception("connection reset")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestAssetGroupLookupErrors:
    """Asset group lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_asset_group_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("customers/123/assetGroups/888")
        mock_client.query.side_effect = RuntimeError("permission denied")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()
        assert any("Asset group lookup failed" in r.message for r in caplog.records)

    def test_asset_group_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("customers/123/assetGroupAssets/888~999")
        mock_client.query.side_effect = Exception("server error")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestBiddingStrategyLookupErrors:
    """Bidding strategy lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_bidding_strategy_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("customers/123/biddingStrategies/333")
        mock_client.query.side_effect = RuntimeError("quota exceeded")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()
        assert any("Bidding strategy lookup failed" in r.message for r in caplog.records)

    def test_bidding_strategy_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("customers/123/biddingStrategies/333")
        mock_client.query.side_effect = Exception("unknown")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestMixedOperations:
    """Mix: bezpośrednie ID + failujące lookupy → zwraca co się da."""

    def test_direct_ids_survive_failed_lookups(self, mock_client):
        """Bezpośredni campaign ID jest zwracany mimo failujących lookupów."""
        ops = [
            _make_op("customers/123/campaigns/100"),           # direct → 100
            _make_op("customers/123/campaignBudgets/999"),     # lookup → fail
            _make_op("customers/123/adGroups/555"),            # lookup → fail
        ]
        mock_client.query.side_effect = RuntimeError("all lookups fail")

        result = mock_client._extract_campaign_ids(ops)

        assert "100" in result  # direct przeżył
        assert len(result) == 1  # lookupy failnęły

    def test_partial_lookup_success(self, mock_client):
        """Niektóre lookupy działają, inne nie — zwraca co się da."""
        ops = [
            _make_op("customers/123/campaignBudgets/999"),     # lookup
            _make_op("customers/123/adGroups/555"),            # lookup
        ]

        call_count = 0

        def query_side_effect(gaql):
            nonlocal call_count
            call_count += 1
            if "campaign_budget" in gaql:
                return [{"id": "200"}]
            raise RuntimeError("adgroup lookup failed")

        mock_client.query.side_effect = query_side_effect

        result = mock_client._extract_campaign_ids(ops)

        assert "200" in result  # budget lookup OK
        assert len(result) == 1  # adgroup lookup failnął
