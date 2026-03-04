"""Testy _extract_campaign_ids — ekstrakcja campaign ID z proto attrs + error paths."""

import logging

import pytest
from unittest.mock import MagicMock

from bdos.core.client import AdsClient


@pytest.fixture
def mock_client():
    """AdsClient z mockowanymi zależnościami."""
    c = MagicMock(spec=AdsClient)
    c._extract_campaign_ids = AdsClient._extract_campaign_ids.__get__(c)
    c._collect_resource_names = AdsClient._collect_resource_names.__get__(c)
    c._LABEL_OP_FIELDS = AdsClient._LABEL_OP_FIELDS
    c._RN_FIELDS = AdsClient._RN_FIELDS
    c.account = MagicMock()
    c.account.id = "1234567890"
    return c


def _make_op(op_field: str, rn: str, action: str = "create",
             extra_rns: dict | None = None):
    """Tworzy mock operacji z atrybutami proto (nie str()).

    Args:
        op_field: nazwa pola operacji, np. "campaign_operation"
        rn: resource_name zasobu
        action: "create", "update" lub "remove"
        extra_rns: dodatkowe pola resource name na zasobie, np. {"campaign": "customers/123/campaigns/456"}
    """
    op = MagicMock()
    op._pb.HasField.side_effect = ValueError("no such field")

    # Wszystkie znane pola operacji = None
    for field in AdsClient._LABEL_OP_FIELDS:
        setattr(op, field, None)
    # Label/skip fields
    op.campaign_label_operation = None
    op.label_operation = None

    if action == "remove":
        # remove zwraca resource_name jako string bezpośrednio
        sub_op = MagicMock()
        sub_op.create = None
        sub_op.update = None
        sub_op.remove = rn
        setattr(op, op_field, sub_op)
    else:
        # create/update zwraca obiekt z resource_name i innymi RN polami
        resource = MagicMock()
        for attr in AdsClient._RN_FIELDS:
            setattr(resource, attr, "")
        resource.resource_name = rn
        if extra_rns:
            for k, v in extra_rns.items():
                setattr(resource, k, v)

        sub_op = MagicMock()
        sub_op.create = resource if action == "create" else None
        sub_op.update = resource if action == "update" else None
        sub_op.remove = None
        setattr(op, op_field, sub_op)

    return op


class TestExtractCampaignIdsDirect:
    """Testy bezpośredniego wyciągania campaign ID (bez lookup)."""

    def test_direct_campaign_id(self, mock_client):
        op = _make_op("campaign_operation", "customers/123/campaigns/456")
        result = mock_client._extract_campaign_ids([op])
        assert "456" in result

    def test_campaign_criteria(self, mock_client):
        op = _make_op(
            "campaign_criterion_operation",
            "customers/123/campaignCriteria/789~111",
            extra_rns={"campaign": "customers/123/campaigns/789"},
        )
        result = mock_client._extract_campaign_ids([op])
        assert "789" in result

    def test_temp_ids_ignored(self, mock_client):
        """Temp IDs (ujemne) z create operations nie są zbierane."""
        op = _make_op("campaign_operation", "customers/123/campaigns/-1")
        result = mock_client._extract_campaign_ids([op])
        assert result == set()

    def test_update_operation(self, mock_client):
        op = _make_op("campaign_operation", "customers/123/campaigns/456",
                       action="update")
        result = mock_client._extract_campaign_ids([op])
        assert "456" in result


class TestBudgetLookupErrors:
    """Budget lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_budget_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("campaign_budget_operation",
                       "customers/123/campaignBudgets/999")
        mock_client.query.side_effect = RuntimeError("API error")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()
        assert any("Budget lookup failed" in r.message for r in caplog.records)

    def test_budget_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("campaign_budget_operation",
                       "customers/123/campaignBudgets/999")
        mock_client.query.side_effect = RuntimeError("unexpected")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestAdGroupLookupErrors:
    """Ad group lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_adgroup_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("ad_group_operation",
                       "customers/123/adGroups/555")
        mock_client.query.side_effect = RuntimeError("timeout")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()
        assert any("Ad group lookup failed" in r.message for r in caplog.records)

    def test_adgroup_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("ad_group_ad_operation",
                       "customers/123/adGroupAds/555~777")
        mock_client.query.side_effect = RuntimeError("connection reset")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestAssetGroupLookupErrors:
    """Asset group lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_asset_group_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("asset_group_operation",
                       "customers/123/assetGroups/888")
        mock_client.query.side_effect = RuntimeError("permission denied")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()
        assert any("Asset group lookup failed" in r.message for r in caplog.records)

    def test_asset_group_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("asset_group_asset_operation",
                       "customers/123/assetGroupAssets/888~999")
        mock_client.query.side_effect = RuntimeError("server error")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestBiddingStrategyLookupErrors:
    """Bidding strategy lookup — query rzuca wyjątek → log.debug, kontynuacja."""

    def test_bidding_strategy_lookup_failure_logs_debug(self, mock_client, caplog):
        op = _make_op("bidding_strategy_operation",
                       "customers/123/biddingStrategies/333")
        mock_client.query.side_effect = RuntimeError("quota exceeded")

        with caplog.at_level(logging.DEBUG, logger="bdos.core.client"):
            result = mock_client._extract_campaign_ids([op])

        assert result == set()
        assert any("Bidding strategy lookup failed" in r.message for r in caplog.records)

    def test_bidding_strategy_lookup_failure_doesnt_crash(self, mock_client):
        op = _make_op("bidding_strategy_operation",
                       "customers/123/biddingStrategies/333")
        mock_client.query.side_effect = RuntimeError("unknown")

        result = mock_client._extract_campaign_ids([op])
        assert isinstance(result, set)


class TestMixedOperations:
    """Mix: bezpośrednie ID + failujące lookupy → zwraca co się da."""

    def test_direct_ids_survive_failed_lookups(self, mock_client):
        """Bezpośredni campaign ID jest zwracany mimo failujących lookupów."""
        ops = [
            _make_op("campaign_operation",
                      "customers/123/campaigns/100"),
            _make_op("campaign_budget_operation",
                      "customers/123/campaignBudgets/999"),
            _make_op("ad_group_operation",
                      "customers/123/adGroups/555"),
        ]
        mock_client.query.side_effect = RuntimeError("all lookups fail")

        result = mock_client._extract_campaign_ids(ops)

        assert "100" in result
        assert len(result) == 1

    def test_partial_lookup_success(self, mock_client):
        """Niektóre lookupy działają, inne nie — zwraca co się da."""
        ops = [
            _make_op("campaign_budget_operation",
                      "customers/123/campaignBudgets/999"),
            _make_op("ad_group_operation",
                      "customers/123/adGroups/555"),
        ]

        def query_side_effect(gaql):
            if "campaign_budget" in gaql:
                return [{"id": "200"}]
            raise RuntimeError("adgroup lookup failed")

        mock_client.query.side_effect = query_side_effect

        result = mock_client._extract_campaign_ids(ops)

        assert "200" in result
        assert len(result) == 1


class TestCollectResourceNames:
    """Testy _collect_resource_names — ekstrakcja RN z proto attrs."""

    def test_create_operation(self, mock_client):
        op = _make_op("campaign_operation", "customers/123/campaigns/456")
        rns = mock_client._collect_resource_names(op)
        assert "customers/123/campaigns/456" in rns

    def test_remove_operation(self, mock_client):
        op = _make_op("campaign_operation", "customers/123/campaigns/456",
                       action="remove")
        rns = mock_client._collect_resource_names(op)
        assert "customers/123/campaigns/456" in rns

    def test_extra_rn_fields(self, mock_client):
        op = _make_op("ad_group_operation", "customers/123/adGroups/555",
                       extra_rns={"campaign": "customers/123/campaigns/456"})
        rns = mock_client._collect_resource_names(op)
        assert "customers/123/campaigns/456" in rns

    def test_unknown_operation_returns_empty(self, mock_client):
        """Operacja bez żadnego znanego pola → pusta lista."""
        op = MagicMock()
        op._pb.HasField.side_effect = ValueError()
        for field in AdsClient._LABEL_OP_FIELDS:
            setattr(op, field, None)
        rns = mock_client._collect_resource_names(op)
        assert rns == []
