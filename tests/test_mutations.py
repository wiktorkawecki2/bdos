"""Testy mutations.py — walidacja, dry_run, error handling, live paths."""

import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from dataclasses import dataclass

from bdos.core.mutations import (
    _validate_kwargs,
    _resolve_campaign,
    _friendly_error,
    _build_listing_group_filters,
    pause_campaign,
    enable_campaign,
    change_budget,
    add_negatives,
    create_rsa,
    create_dsa,
    change_bidding,
    create_pmax_feed_only,
    manage_listing_groups,
    PAUSED, ENABLED, UNIT_INCLUDED, UNIT_EXCLUDED, SUBDIVISION,
)
from google.ads.googleads.errors import GoogleAdsException


# ═══════════════════════════════════════════════════════════════════
# FIXTURES
# ═══════════════════════════════════════════════════════════════════

@dataclass
class MockSafety:
    require_confirm_above: float | None = None
    min_budget: float | None = None


@dataclass
class MockProfile:
    target_roas: float | None = None
    target_cpa: float | None = None


@dataclass
class MockAccount:
    id: str = "123-456-7890"
    currency: str = "PLN"
    skip_labels: bool = True
    safety: MockSafety = None
    profile: MockProfile = None

    def __post_init__(self):
        if self.safety is None:
            self.safety = MockSafety()
        if self.profile is None:
            self.profile = MockProfile()


@pytest.fixture
def ctx():
    """Mock BdosContext z client.query() i client.mutate()."""
    c = MagicMock()
    c.account = MockAccount()
    c.client.query.return_value = []
    c.client.mutate.return_value = {"response": MagicMock()}
    c.client._client.get_service.return_value = MagicMock()
    return c


def _campaign_row(id=12345, name="Test Campaign", status="enabled", budget="customers/1234567890/campaignBudgets/111"):
    return {"id": id, "name": name, "status": status, "campaign_budget": budget}


# ═══════════════════════════════════════════════════════════════════
# _validate_kwargs
# ═══════════════════════════════════════════════════════════════════

class TestValidateKwargs:
    def test_no_kwargs_passes(self):
        _validate_kwargs("func", {}, {"bad": "hint"})

    def test_known_bad_param_raises_with_hint(self):
        with pytest.raises(TypeError, match="Użyj: campaign="):
            _validate_kwargs("func", {"campaign_id": 1}, {"campaign_id": "Użyj: campaign=<nazwa>"})

    def test_unknown_param_raises(self):
        with pytest.raises(TypeError, match="nieznane parametry"):
            _validate_kwargs("func", {"foo": 1}, {"bar": "hint"})


# ═══════════════════════════════════════════════════════════════════
# _friendly_error
# ═══════════════════════════════════════════════════════════════════

class TestFriendlyError:
    def test_redacts_developer_token(self):
        msg = _friendly_error(Exception('developer_token: "abc123secret"'))
        assert "abc123" not in msg
        assert "REDACTED" in msg

    def test_redacts_account_id(self):
        msg = _friendly_error(Exception("Error on account 123-456-7890"))
        assert "123-456-7890" not in msg
        assert "***-***-****" in msg

    def test_resource_not_found(self):
        msg = _friendly_error(Exception("RESOURCE_NOT_FOUND"))
        assert "Nie znaleziono zasobu" in msg

    def test_duplicate(self):
        msg = _friendly_error(Exception("DUPLICATE"))
        assert "już istnieje" in msg

    def test_quota_error(self):
        msg = _friendly_error(Exception("QUOTA_ERROR"))
        assert "limit API" in msg

    def test_truncates_long_messages(self):
        msg = _friendly_error(Exception("x" * 500))
        assert len(msg) <= 300


# ═══════════════════════════════════════════════════════════════════
# _resolve_campaign
# ═══════════════════════════════════════════════════════════════════

class TestResolveCampaign:
    def test_not_found_raises(self, ctx):
        ctx.client.query.return_value = []
        with pytest.raises(ValueError, match="Nie znaleziono kampanii"):
            _resolve_campaign(ctx, "Nonexistent")

    def test_multiple_matches_raises(self, ctx):
        ctx.client.query.return_value = [
            _campaign_row(id=1, name="Campaign A"),
            _campaign_row(id=2, name="Campaign B"),
        ]
        with pytest.raises(ValueError, match="Znaleziono 2 kampanii"):
            _resolve_campaign(ctx, "Campaign")

    def test_found_by_id(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        result = _resolve_campaign(ctx, "12345")
        assert result["id"] == "12345"
        assert result["name"] == "Test Campaign"
        assert "resource_name" in result

    def test_found_by_name(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        result = _resolve_campaign(ctx, "Test Campaign")
        assert result["name"] == "Test Campaign"

    def test_escapes_quotes_in_name(self, ctx):
        ctx.client.query.return_value = [_campaign_row(name="O'Brien")]
        _resolve_campaign(ctx, "O'Brien")
        call_args = ctx.client.query.call_args[0][0]
        assert "\\'" in call_args


# ═══════════════════════════════════════════════════════════════════
# pause_campaign
# ═══════════════════════════════════════════════════════════════════

class TestPauseCampaign:
    def test_missing_campaign_param(self, ctx):
        r = pause_campaign(ctx)
        assert r["success"] is False
        assert "wymagany" in r["error"]

    def test_bad_kwarg_raises(self, ctx):
        with pytest.raises(TypeError, match="campaign_id"):
            pause_campaign(ctx, campaign_id=123)

    def test_already_paused(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="paused")]
        r = pause_campaign(ctx, campaign="Test")
        assert r["success"] is False
        assert "już wstrzymana" in r["error"]

    def test_removed_campaign(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="removed")]
        r = pause_campaign(ctx, campaign="Test")
        assert r["success"] is False
        assert "usunięta" in r["error"]

    def test_dry_run_preview(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="enabled")]
        r = pause_campaign(ctx, campaign="Test", dry_run=True)
        assert r["success"] is True
        assert r["dry_run"] is True
        assert r["preview"]["action"] == "PAUSE"

    def test_live_calls_mutate(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="enabled")]
        r = pause_campaign(ctx, campaign="Test", dry_run=False)
        assert r["success"] is True
        assert r["dry_run"] is False
        assert r["new_status"] == "PAUSED"
        ctx.client.mutate.assert_called_once()

    def test_api_error_returns_friendly(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="enabled")]
        ctx.client.mutate.side_effect = GoogleAdsException(
            MagicMock(), MagicMock(), MagicMock(), "123"
        )
        r = pause_campaign(ctx, campaign="Test", dry_run=False)
        assert r["success"] is False
        assert "Błąd wstrzymywania" in r["error"]


# ═══════════════════════════════════════════════════════════════════
# enable_campaign
# ═══════════════════════════════════════════════════════════════════

class TestEnableCampaign:
    def test_missing_campaign_param(self, ctx):
        r = enable_campaign(ctx)
        assert r["success"] is False

    def test_already_enabled(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="enabled")]
        r = enable_campaign(ctx, campaign="Test")
        assert r["success"] is False
        assert "już włączona" in r["error"]

    def test_dry_run_preview(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="paused")]
        r = enable_campaign(ctx, campaign="Test", dry_run=True)
        assert r["success"] is True
        assert r["preview"]["action"] == "ENABLE"

    def test_live_calls_mutate(self, ctx):
        ctx.client.query.return_value = [_campaign_row(status="paused")]
        r = enable_campaign(ctx, campaign="Test", dry_run=False)
        assert r["success"] is True
        assert r["new_status"] == "ENABLED"
        ctx.client.mutate.assert_called_once()


# ═══════════════════════════════════════════════════════════════════
# change_budget
# ═══════════════════════════════════════════════════════════════════

class TestChangeBudget:
    def test_missing_campaign(self, ctx):
        r = change_budget(ctx, new_daily=50)
        assert r["success"] is False

    def test_missing_new_daily(self, ctx):
        r = change_budget(ctx, campaign="Test")
        assert r["success"] is False
        assert "new_daily" in r["error"]

    def test_negative_budget(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        r = change_budget(ctx, campaign="Test", new_daily=-10)
        assert r["success"] is False
        assert "> 0" in r["error"]

    def test_safety_max_limit(self, ctx):
        ctx.account.safety.require_confirm_above = 100
        ctx.client.query.side_effect = [
            [_campaign_row()],  # _resolve_campaign
            [{"budget": 50, "resource_name": "rn"}],  # budget query
        ]
        r = change_budget(ctx, campaign="Test", new_daily=200)
        assert r["success"] is False
        assert "limit" in r["error"]

    def test_safety_min_limit(self, ctx):
        ctx.account.safety.min_budget = 20
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"budget": 50, "resource_name": "rn"}],
        ]
        r = change_budget(ctx, campaign="Test", new_daily=10)
        assert r["success"] is False
        assert "minimum" in r["error"]

    def test_dry_run_with_warning(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"budget": 50, "resource_name": "rn"}],
        ]
        r = change_budget(ctx, campaign="Test", new_daily=100, dry_run=True)
        assert r["success"] is True
        assert r["dry_run"] is True
        assert r["preview"]["change_pct"] == 100.0
        assert len(r["preview"]["warnings"]) > 0  # >30% warning

    def test_dry_run_no_warning_small_change(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"budget": 100, "resource_name": "rn"}],
        ]
        r = change_budget(ctx, campaign="Test", new_daily=110, dry_run=True)
        assert r["success"] is True
        assert len(r["preview"]["warnings"]) == 0

    def test_live_calls_mutate(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"budget": 50, "resource_name": "rn"}],
        ]
        r = change_budget(ctx, campaign="Test", new_daily=60, dry_run=False)
        assert r["success"] is True
        assert r["dry_run"] is False
        ctx.client.mutate.assert_called_once()


# ═══════════════════════════════════════════════════════════════════
# add_negatives
# ═══════════════════════════════════════════════════════════════════

class TestAddNegatives:
    def test_missing_campaign(self, ctx):
        r = add_negatives(ctx, keywords=["test"])
        assert r["success"] is False

    def test_empty_keywords(self, ctx):
        r = add_negatives(ctx, campaign="Test", keywords=[])
        assert r["success"] is False
        assert "pusta" in r["error"]

    def test_match_type_single_word_broad(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        r = add_negatives(ctx, campaign="Test", keywords=["darmowe"], dry_run=True)
        assert r["preview"]["keywords"][0]["match_name"] == "broad"

    def test_match_type_multi_word_phrase(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        r = add_negatives(ctx, campaign="Test", keywords=["za darmo"], dry_run=True)
        assert r["preview"]["keywords"][0]["match_name"] == "phrase"

    def test_dry_run_shows_count(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        r = add_negatives(ctx, campaign="Test", keywords=["a", "b c"], dry_run=True)
        assert r["preview"]["count"] == 2

    def test_live_calls_mutate(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        r = add_negatives(ctx, campaign="Test", keywords=["test"], dry_run=False)
        assert r["success"] is True
        assert r["added_count"] == 1
        ctx.client.mutate.assert_called_once()


# ═══════════════════════════════════════════════════════════════════
# create_rsa
# ═══════════════════════════════════════════════════════════════════

class TestCreateRsa:
    VALID_HEADLINES = ["Headline 1", "Headline 2", "Headline 3"]
    VALID_DESCRIPTIONS = ["Description one here", "Description two here"]

    def test_missing_campaign(self, ctx):
        r = create_rsa(ctx, ad_group="AG", headlines=self.VALID_HEADLINES,
                       descriptions=self.VALID_DESCRIPTIONS, final_url="https://x.com")
        assert r["success"] is False

    def test_missing_ad_group(self, ctx):
        r = create_rsa(ctx, campaign="C", headlines=self.VALID_HEADLINES,
                       descriptions=self.VALID_DESCRIPTIONS, final_url="https://x.com")
        assert r["success"] is False

    def test_headline_too_long(self, ctx):
        r = create_rsa(ctx, campaign="C", ad_group="AG",
                       headlines=["x" * 31, "ok", "ok"],
                       descriptions=self.VALID_DESCRIPTIONS, final_url="https://x.com")
        assert r["success"] is False
        assert "za długi" in r["error"]

    def test_description_too_long(self, ctx):
        r = create_rsa(ctx, campaign="C", ad_group="AG",
                       headlines=self.VALID_HEADLINES,
                       descriptions=["x" * 91, "ok"], final_url="https://x.com")
        assert r["success"] is False
        assert "za długi" in r["error"]

    def test_too_few_headlines(self, ctx):
        r = create_rsa(ctx, campaign="C", ad_group="AG",
                       headlines=["H1", "H2"],
                       descriptions=self.VALID_DESCRIPTIONS, final_url="https://x.com")
        assert r["success"] is False
        assert "Za mało nagłówków" in r["error"]

    def test_too_many_headlines(self, ctx):
        r = create_rsa(ctx, campaign="C", ad_group="AG",
                       headlines=[f"H{i}" for i in range(16)],
                       descriptions=self.VALID_DESCRIPTIONS, final_url="https://x.com")
        assert r["success"] is False
        assert "Za dużo nagłówków" in r["error"]

    def test_too_few_descriptions(self, ctx):
        r = create_rsa(ctx, campaign="C", ad_group="AG",
                       headlines=self.VALID_HEADLINES,
                       descriptions=["D1"], final_url="https://x.com")
        assert r["success"] is False
        assert "Za mało opisów" in r["error"]

    def test_too_many_descriptions(self, ctx):
        r = create_rsa(ctx, campaign="C", ad_group="AG",
                       headlines=self.VALID_HEADLINES,
                       descriptions=[f"D{i}" for i in range(5)], final_url="https://x.com")
        assert r["success"] is False
        assert "Za dużo opisów" in r["error"]

    def test_path_too_long(self, ctx):
        r = create_rsa(ctx, campaign="C", ad_group="AG",
                       headlines=self.VALID_HEADLINES,
                       descriptions=self.VALID_DESCRIPTIONS,
                       final_url="https://x.com", path1="x" * 16)
        assert r["success"] is False
        assert "Path1 za długi" in r["error"]

    def test_rejects_dsa_ad_group(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],  # _resolve_campaign
            [{"ad_group_id": 1, "ad_group_name": "DSA Group", "ad_group_status": "enabled", "ad_group_type": "search_dynamic_ads"}],
        ]
        r = create_rsa(ctx, campaign="C", ad_group="DSA Group",
                       headlines=self.VALID_HEADLINES,
                       descriptions=self.VALID_DESCRIPTIONS, final_url="https://x.com")
        assert r["success"] is False
        assert "DSA" in r["error"]

    def test_dry_run_preview(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"ad_group_id": 1, "ad_group_name": "AG1", "ad_group_status": "enabled", "ad_group_type": "search_standard"}],
        ]
        r = create_rsa(ctx, campaign="C", ad_group="AG1",
                       headlines=self.VALID_HEADLINES,
                       descriptions=self.VALID_DESCRIPTIONS,
                       final_url="https://x.com", dry_run=True)
        assert r["success"] is True
        assert r["dry_run"] is True
        assert len(r["preview"]["headlines"]) == 3


# ═══════════════════════════════════════════════════════════════════
# create_dsa
# ═══════════════════════════════════════════════════════════════════

class TestCreateDsa:
    def test_missing_params(self, ctx):
        assert create_dsa(ctx)["success"] is False
        assert create_dsa(ctx, campaign="C")["success"] is False
        assert create_dsa(ctx, campaign="C", ad_group="AG")["success"] is False
        assert create_dsa(ctx, campaign="C", ad_group="AG", description="D1")["success"] is False

    def test_description_too_long(self, ctx):
        r = create_dsa(ctx, campaign="C", ad_group="AG",
                       description="x" * 91, description2="ok")
        assert r["success"] is False
        assert "za długi" in r["error"]

    def test_rejects_non_dsa_ad_group(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"ad_group_id": 1, "ad_group_name": "Standard", "ad_group_type": "search_standard"}],
        ]
        r = create_dsa(ctx, campaign="C", ad_group="Standard",
                       description="D1", description2="D2")
        assert r["success"] is False
        assert "SEARCH_DYNAMIC_ADS" in r["error"]

    def test_dry_run_preview(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"ad_group_id": 1, "ad_group_name": "DSA", "ad_group_type": "search_dynamic_ads"}],
        ]
        r = create_dsa(ctx, campaign="C", ad_group="DSA",
                       description="Desc1", description2="Desc2", dry_run=True)
        assert r["success"] is True
        assert r["dry_run"] is True
        assert "Nagłówki" in r["preview"]["note"]


# ═══════════════════════════════════════════════════════════════════
# change_bidding
# ═══════════════════════════════════════════════════════════════════

class TestChangeBidding:
    def test_missing_campaign(self, ctx):
        r = change_bidding(ctx, strategy="max_value")
        assert r["success"] is False

    def test_missing_strategy(self, ctx):
        r = change_bidding(ctx, campaign="Test")
        assert r["success"] is False

    def test_invalid_strategy(self, ctx):
        r = change_bidding(ctx, campaign="Test", strategy="invalid")
        assert r["success"] is False
        assert "Nieznana strategia" in r["error"]

    def test_target_roas_requires_value(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        ctx.account.profile.target_roas = None
        r = change_bidding(ctx, campaign="Test", strategy="target_roas")
        assert r["success"] is False
        assert "target_roas wymagany" in r["error"]

    def test_target_cpa_requires_value(self, ctx):
        ctx.client.query.return_value = [_campaign_row()]
        ctx.account.profile.target_cpa = None
        r = change_bidding(ctx, campaign="Test", strategy="target_cpa")
        assert r["success"] is False
        assert "target_cpa wymagany" in r["error"]

    def test_target_roas_from_profile(self, ctx):
        ctx.account.profile.target_roas = 5.0
        ctx.client.query.side_effect = [
            [_campaign_row()],  # _resolve_campaign
            [{"bidding_strategy_type": "maximize_conversion_value"}],  # current strategy
            [{"target_roas": 0.0}],  # goal_mcv (maximize_*)
            [{"target_roas": 0.0}],  # goal_std (standalone)
        ]
        r = change_bidding(ctx, campaign="Test", strategy="target_roas", dry_run=True)
        assert r["success"] is True
        assert r["preview"]["target_roas"] == 5.0

    def test_dry_run_all_strategies(self, ctx):
        for strategy in ("max_value", "max_conversions", "manual_cpc", "target_impression_share"):
            ctx.client.query.side_effect = [
                [_campaign_row()],
                [{"bidding_strategy_type": "old"}],
                [{"target_roas": 0.0}],  # goal_mcv
                [{"target_roas": 0.0}],  # goal_std
            ]
            r = change_bidding(ctx, campaign="Test", strategy=strategy, dry_run=True)
            assert r["success"] is True, f"Failed for {strategy}"
            assert r["preview"]["new_strategy"] == strategy

    def test_live_calls_mutate(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"bidding_strategy_type": "old"}],
            [{"target_roas": 0.0}],  # goal_mcv
            [{"target_roas": 0.0}],  # goal_std
        ]
        r = change_bidding(ctx, campaign="Test", strategy="max_value", dry_run=False)
        assert r["success"] is True
        assert r["dry_run"] is False
        ctx.client.mutate.assert_called_once()


# ═══════════════════════════════════════════════════════════════════
# create_pmax_feed_only
# ═══════════════════════════════════════════════════════════════════

class TestCreatePmaxFeedOnly:
    def test_empty_name(self, ctx):
        r = create_pmax_feed_only(ctx, name="", product_types=["Shoes"])
        assert r["success"] is False
        assert "Nazwa" in r["error"]

    def test_empty_product_types(self, ctx):
        r = create_pmax_feed_only(ctx, name="Test", product_types=[])
        assert r["success"] is False

    def test_negative_budget(self, ctx):
        r = create_pmax_feed_only(ctx, name="Test", product_types=["Shoes"], budget_daily=-5)
        assert r["success"] is False
        assert "> 0" in r["error"]

    def test_invalid_product_type_level_falls_back_to_l1(self, ctx):
        """Legacy: invalid level treated as level 1."""
        r = create_pmax_feed_only(ctx, name="Test", product_types=["Shoes"],
                                  product_type_level=3, merchant_id=12345, dry_run=True)
        assert r["success"] is True
        assert r["preview"]["listing_filters"] == [{"dimension": "product_type_l1", "values": ["Shoes"]}]

    def test_level2_without_parent_falls_back_to_l1(self, ctx):
        """Legacy: level=2 without parent treated as level 1."""
        r = create_pmax_feed_only(ctx, name="Test", product_types=["Boots"],
                                  product_type_level=2, parent_product_type=None,
                                  merchant_id=12345, dry_run=True)
        assert r["success"] is True
        assert r["preview"]["listing_filters"] == [{"dimension": "product_type_l1", "values": ["Boots"]}]

    def test_no_merchant_id_detected(self, ctx):
        ctx.client.query.return_value = []  # _detect_merchant_id returns None
        r = create_pmax_feed_only(ctx, name="Test", product_types=["Shoes"])
        assert r["success"] is False
        assert "merchant_id" in r["error"]

    def test_safety_budget_limit(self, ctx):
        ctx.account.safety.require_confirm_above = 50
        r = create_pmax_feed_only(ctx, name="Test", product_types=["Shoes"],
                                  budget_daily=100, merchant_id=12345)
        assert r["success"] is False
        assert "limit" in r["error"]

    def test_target_roas_required(self, ctx):
        ctx.account.profile.target_roas = None
        r = create_pmax_feed_only(ctx, name="Test", product_types=["Shoes"],
                                  bidding="target_roas", merchant_id=12345)
        assert r["success"] is False
        assert "target_roas" in r["error"]

    def test_dry_run_preview(self, ctx):
        r = create_pmax_feed_only(ctx, name="PMax Test", product_types=["Shoes", "Bags"],
                                  budget_daily=20, merchant_id=12345, dry_run=True)
        assert r["success"] is True
        assert r["dry_run"] is True
        assert r["preview"]["name"] == "PMax Test"
        assert r["preview"]["listing_filters"] == [{"dimension": "product_type_l1", "values": ["Shoes", "Bags"]}]
        assert r["preview"]["status"] == "PAUSED"

    def test_dry_run_level2_preview(self, ctx):
        r = create_pmax_feed_only(ctx, name="PMax L2", product_types=["Boots"],
                                  product_type_level=2, parent_product_type="Shoes",
                                  merchant_id=12345, dry_run=True)
        assert r["success"] is True
        lf = r["preview"]["listing_filters"]
        assert lf[0] == {"dimension": "product_type_l1", "values": ["Shoes"]}
        assert lf[1] == {"dimension": "product_type_l2", "values": ["Boots"]}

    def test_bad_kwarg_raises(self, ctx):
        with pytest.raises(TypeError, match="budget_daily"):
            create_pmax_feed_only(ctx, name="Test", product_types=["X"], budget=50)


# ═══════════════════════════════════════════════════════════════════
# manage_listing_groups
# ═══════════════════════════════════════════════════════════════════

class TestManageListingGroups:
    def test_missing_campaign(self, ctx):
        r = manage_listing_groups(ctx, product_types=["Shoes"])
        assert r["success"] is False

    def test_missing_product_types(self, ctx):
        r = manage_listing_groups(ctx, campaign="Test")
        assert r["success"] is False

    def test_invalid_action(self, ctx):
        r = manage_listing_groups(ctx, campaign="Test", product_types=["X"], action="delete")
        assert r["success"] is False
        assert "Nieznana akcja" in r["error"]

    def test_no_asset_groups(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],  # _resolve_campaign
            [],  # asset groups query
        ]
        r = manage_listing_groups(ctx, campaign="Test", product_types=["Shoes"])
        assert r["success"] is False
        assert "nie ma asset groups" in r["error"]

    def test_multiple_asset_groups_requires_param(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"asset_group_id": 1, "asset_group_name": "AG1"},
             {"asset_group_id": 2, "asset_group_name": "AG2"}],
        ]
        r = manage_listing_groups(ctx, campaign="Test", product_types=["Shoes"])
        assert r["success"] is False
        assert "asset_group" in r["error"]

    def test_already_excluded_skipped(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"asset_group_id": 1, "asset_group_name": "AG1"}],
            [{"asset_group_listing_group_filter_type": UNIT_EXCLUDED,
              "value": "Shoes", "level": 2, "resource_name": "rn1",
              "parent_listing_group_filter": "parent_rn"}],
        ]
        r = manage_listing_groups(ctx, campaign="Test", product_types=["Shoes"],
                                  action="exclude", dry_run=True)
        assert r["success"] is True
        assert "Brak zmian" in r["preview"]["message"]

    def test_dry_run_shows_changes(self, ctx):
        ctx.client.query.side_effect = [
            [_campaign_row()],
            [{"asset_group_id": 1, "asset_group_name": "AG1"}],
            [{"asset_group_listing_group_filter_type": UNIT_INCLUDED,
              "value": "Shoes", "level": 2, "resource_name": "rn1",
              "parent_listing_group_filter": "parent_rn"}],
        ]
        r = manage_listing_groups(ctx, campaign="Test", product_types=["Shoes"],
                                  action="exclude", dry_run=True)
        assert r["success"] is True
        assert r["dry_run"] is True
        assert len(r["preview"]["changes"]) == 1
        assert r["preview"]["changes"][0]["old"] == "INCLUDED"
        assert r["preview"]["changes"][0]["new"] == "EXCLUDED"


# ═══════════════════════════════════════════════════════════════════
# _build_listing_group_filters
# ═══════════════════════════════════════════════════════════════════

class TestBuildListingGroupFilters:
    def test_level1_ops_count(self):
        """Root + N types + 1 everything_else = N+2 ops."""
        ops = _build_listing_group_filters(
            cid="1234567890", ag_id="100", ag_rn="customers/1234567890/assetGroups/100",
            listing_filters=[{"dimension": "product_type_l1", "values": ["Shoes", "Bags"]}],
        )
        assert len(ops) == 4  # root + 2 types + everything_else

    def test_level2_ops_count(self):
        """Root + parent_l1 + N l2_types + l2_ee + l1_ee = N+4 ops."""
        ops = _build_listing_group_filters(
            cid="1234567890", ag_id="100", ag_rn="customers/1234567890/assetGroups/100",
            listing_filters=[
                {"dimension": "product_type_l1", "values": ["Shoes"]},
                {"dimension": "product_type_l2", "values": ["Boots", "Sandals"]},
            ],
        )
        assert len(ops) == 6  # root + parent_l1 + 2 l2_types + l2_ee + l1_ee

    def test_temp_ids_are_negative(self):
        ops = _build_listing_group_filters(
            cid="1234567890", ag_id="100", ag_rn="customers/1234567890/assetGroups/100",
            listing_filters=[{"dimension": "product_type_l1", "values": ["Shoes"]}],
        )
        for op in ops:
            rn = op.asset_group_listing_group_filter_operation.create.resource_name
            temp_id = rn.split("~")[-1]
            assert int(temp_id) < 0
