"""Testy safety enforcement — _find_remove_operations, _check_budget_bounds."""

import pytest
from unittest.mock import MagicMock

from bdos.core.client import AdsClient, SafetyViolation
from bdos.core.registry import Account, SafetyLimits

from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.campaign_service import CampaignOperation
from google.ads.googleads.v23.services.types.ad_group_service import AdGroupOperation
from google.ads.googleads.v23.services.types.ad_group_ad_service import AdGroupAdOperation
from google.ads.googleads.v23.services.types.campaign_budget_service import CampaignBudgetOperation
from google.ads.googleads.v23.resources.types.campaign_budget import CampaignBudget


@pytest.fixture
def client():
    """AdsClient z mockowanym _client i safety defaults."""
    account = Account(
        name="Test", id="123-456-7890", currency="PLN",
        safety=SafetyLimits(block_remove=True, require_confirm_above=500, min_budget=5),
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("bdos.core.client._GoogleAdsClient", MagicMock())
        mp.setattr("bdos.engine.query_engine.check_api_version", lambda: None)
        c = AdsClient.__new__(AdsClient)
        c.account = account
        c._client = MagicMock()
        c.store = None
    return c


# ═══════════════════════════════════════════════════════════════════
# _find_remove_operations — proto attributes (nie regex na str)
# ═══════════════════════════════════════════════════════════════════

class TestFindRemoveOperations:
    def test_detects_campaign_remove(self, client):
        op = MutateOperation()
        op.campaign_operation = CampaignOperation(
            remove="customers/1234567890/campaigns/999"
        )
        result = client._find_remove_operations([op])
        assert len(result) == 1
        assert "campaigns/999" in result[0]

    def test_detects_ad_group_remove(self, client):
        op = MutateOperation()
        op.ad_group_operation = AdGroupOperation(
            remove="customers/1234567890/adGroups/555"
        )
        result = client._find_remove_operations([op])
        assert len(result) == 1
        assert "adGroups/555" in result[0]

    def test_detects_ad_remove(self, client):
        op = MutateOperation()
        op.ad_group_ad_operation = AdGroupAdOperation(
            remove="customers/1234567890/adGroupAds/111~222"
        )
        result = client._find_remove_operations([op])
        assert len(result) == 1
        assert "adGroupAds/111~222" in result[0]

    def test_ignores_non_remove_operations(self, client):
        op = MutateOperation()
        op.campaign_budget_operation = CampaignBudgetOperation()
        budget = CampaignBudget()
        budget.resource_name = "customers/1234567890/campaignBudgets/-1"
        budget.amount_micros = 50_000_000
        op.campaign_budget_operation.create = budget
        result = client._find_remove_operations([op])
        assert len(result) == 0

    def test_empty_operations(self, client):
        assert client._find_remove_operations([]) == []

    def test_multiple_removes(self, client):
        op1 = MutateOperation()
        op1.campaign_operation = CampaignOperation(
            remove="customers/1234567890/campaigns/1"
        )
        op2 = MutateOperation()
        op2.ad_group_operation = AdGroupOperation(
            remove="customers/1234567890/adGroups/2"
        )
        result = client._find_remove_operations([op1, op2])
        assert len(result) == 2


# ═══════════════════════════════════════════════════════════════════
# _check_budget_bounds — proto attributes
# ═══════════════════════════════════════════════════════════════════

class TestCheckBudgetBounds:
    def _budget_op(self, amount_daily: float, action: str = "create"):
        op = MutateOperation()
        budget = CampaignBudget()
        budget.resource_name = "customers/1234567890/campaignBudgets/42"
        budget.amount_micros = int(amount_daily * 1_000_000)
        bop = CampaignBudgetOperation()
        setattr(bop, action, budget)
        op.campaign_budget_operation = bop
        return op

    def test_over_max(self, client):
        op = self._budget_op(600)
        result = client._check_budget_bounds([op], max_amount=500)
        assert len(result) == 1
        assert "600" in result[0]

    def test_under_min(self, client):
        op = self._budget_op(3)
        result = client._check_budget_bounds([op], min_amount=5)
        assert len(result) == 1
        assert "3" in result[0]

    def test_within_bounds(self, client):
        op = self._budget_op(100)
        assert client._check_budget_bounds([op], max_amount=500) == []
        assert client._check_budget_bounds([op], min_amount=5) == []

    def test_update_operation(self, client):
        op = self._budget_op(800, action="update")
        result = client._check_budget_bounds([op], max_amount=500)
        assert len(result) == 1

    def test_non_budget_operation_ignored(self, client):
        op = MutateOperation()
        op.campaign_operation = CampaignOperation()
        assert client._check_budget_bounds([op], max_amount=500) == []


# ═══════════════════════════════════════════════════════════════════
# _check_safety_limits — integration
# ═══════════════════════════════════════════════════════════════════

class TestCheckSafetyLimits:
    def test_remove_blocked_by_default(self, client):
        op = MutateOperation()
        op.campaign_operation = CampaignOperation(
            remove="customers/1234567890/campaigns/1"
        )
        with pytest.raises(SafetyViolation, match="Usuwanie zablokowane"):
            client._check_safety_limits([op])

    def test_remove_allowed_with_flag(self, client):
        op = MutateOperation()
        op.campaign_operation = CampaignOperation(
            remove="customers/1234567890/campaigns/1"
        )
        # Should not raise
        client._check_safety_limits([op], allow_remove=True)

    def test_over_budget_blocked(self, client):
        op = MutateOperation()
        budget = CampaignBudget()
        budget.resource_name = "customers/1234567890/campaignBudgets/1"
        budget.amount_micros = 600_000_000
        op.campaign_budget_operation = CampaignBudgetOperation(create=budget)
        with pytest.raises(SafetyViolation, match="Budżet przekracza"):
            client._check_safety_limits([op])

    def test_over_budget_allowed_with_flag(self, client):
        op = MutateOperation()
        budget = CampaignBudget()
        budget.resource_name = "customers/1234567890/campaignBudgets/1"
        budget.amount_micros = 600_000_000
        op.campaign_budget_operation = CampaignBudgetOperation(create=budget)
        client._check_safety_limits([op], allow_over_budget=True)

    def test_under_min_always_blocked(self, client):
        op = MutateOperation()
        budget = CampaignBudget()
        budget.resource_name = "customers/1234567890/campaignBudgets/1"
        budget.amount_micros = 2_000_000  # 2 PLN < min 5
        op.campaign_budget_operation = CampaignBudgetOperation(create=budget)
        with pytest.raises(SafetyViolation, match="poniżej minimum"):
            client._check_safety_limits([op])
