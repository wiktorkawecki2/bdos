"""Testy onboarding — profil konta, reguły per cel, safety, light build."""

import pytest

from bdos.core.registry import Account, AccountProfile
from bdos.core.onboarding import (
    AccountMetrics,
    CampaignTypeSummary,
    OpeningReport,
    metrics_from_report,
    generate_rules,
    calculate_safety_limits,
    build_account_data_light,
    build_account_data,
)


@pytest.fixture
def sample_metrics():
    return AccountMetrics(
        account_id="1234567890",
        name="Test Shop",
        currency="PLN",
        campaigns_count=10,
        total_cost=15000,
        total_conversions=120,
        med_cpa=80.0,
        med_roas=450.0,
        med_cpc=2.5,
        med_cost=1200.0,
    )


# --- AccountProfile ---

def test_account_profile_model():
    profile = AccountProfile(
        goal="ecommerce",
        target_roas=500,
        target_cpa=80.0,
        notes="Sezon letni",
        onboarded_at="2026-02-19",
    )
    assert profile.goal == "ecommerce"
    assert profile.target_roas == 500
    assert profile.target_cpa == 80.0
    assert profile.notes == "Sezon letni"
    assert profile.onboarded_at == "2026-02-19"


def test_account_profile_defaults():
    profile = AccountProfile()
    assert profile.goal == ""
    assert profile.target_cpa is None
    assert profile.target_roas is None
    assert profile.notes == ""
    assert profile.onboarded_at == ""


# --- configured default ---

def test_configured_default_false():
    """Nowe konto bez pola configured → False."""
    acc = Account(name="Test", id="123", currency="PLN")
    assert acc.configured is False


def test_configured_true():
    acc = Account(name="Test", id="123", currency="PLN", configured=True)
    assert acc.configured is True


# --- generate_rules per goal ---

def test_generate_rules_ecommerce(sample_metrics):
    rules = generate_rules(sample_metrics, goal="ecommerce", target_roas=500)
    names = [r["name"] for r in rules]
    assert "ROAS poniżej celu" in names
    assert "Spadek wartości konwersji" in names
    # Uniwersalne
    assert "Marnowanie na frazy" in names
    assert "Ograniczenie budżetowe" in names
    # ROAS reguła ma target 500
    roas_rule = next(r for r in rules if r["name"] == "ROAS poniżej celu")
    assert "500" in roas_rule["condition"]
    assert roas_rule["severity"] == "high"


def test_generate_rules_lead_gen(sample_metrics):
    rules = generate_rules(sample_metrics, goal="lead_gen", target_cpa=100)
    names = [r["name"] for r in rules]
    assert "CPA powyżej celu" in names
    assert "CPA rośnie" in names
    assert "Spadek konwersji" in names
    # CPA reguła ma target 100
    cpa_rule = next(r for r in rules if r["name"] == "CPA powyżej celu")
    assert "100" in cpa_rule["condition"]
    assert cpa_rule["severity"] == "high"
    # CPA rośnie ma próg 15% (nie 25%)
    cpa_trend = next(r for r in rules if r["name"] == "CPA rośnie")
    assert "15" in cpa_trend["condition"]


def test_generate_rules_brand(sample_metrics):
    rules = generate_rules(sample_metrics, goal="brand")
    names = [r["name"] for r in rules]
    assert "Utrata IS przez ranking" in names
    assert "Spadek Impression Share" in names
    assert "Spadek CTR" in names
    # Ograniczenie budżetowe z progiem 10% (brand)
    budget_rule = next(r for r in rules if r["name"] == "Ograniczenie budżetowe")
    assert "10" in budget_rule["condition"]
    assert budget_rule["severity"] == "high"


def test_generate_rules_requires_goal(sample_metrics):
    """Brak celu → ValueError."""
    with pytest.raises(ValueError, match="Nieznany cel"):
        generate_rules(sample_metrics, goal="")

    with pytest.raises(ValueError, match="Nieznany cel"):
        generate_rules(sample_metrics, goal="unknown")


# --- calculate_safety_limits ---

def test_calculate_safety_limits_liberal():
    """< 200 PLN/d → liberalne."""
    limits = calculate_safety_limits(100, "PLN")
    assert limits["max_budget_change_pct"] == 50
    assert limits["require_confirm_above"] == 300


def test_calculate_safety_limits_moderate():
    """200–1000 PLN/d → umiarkowane."""
    limits = calculate_safety_limits(500, "PLN")
    assert limits["max_budget_change_pct"] == 40
    assert limits["require_confirm_above"] == 750  # 500 * 1.5


def test_calculate_safety_limits_strict():
    """1000–5000 PLN/d → ścisłe."""
    limits = calculate_safety_limits(3000, "PLN")
    assert limits["max_budget_change_pct"] == 30
    assert limits["require_confirm_above"] == 3000  # 3000 * 1.0


def test_calculate_safety_limits_very_strict():
    """> 5000 PLN/d → bardzo ścisłe."""
    limits = calculate_safety_limits(10000, "PLN")
    assert limits["max_budget_change_pct"] == 20
    assert limits["require_confirm_above"] == 5000  # 10000 * 0.5


# --- build_account_data_light ---

def test_build_account_data_light():
    data = build_account_data_light("1234567890", "Test Shop", "PLN", mcc_id="9990358391")
    assert data["configured"] is False
    assert data["rules"] == []
    assert data["name"] == "Test Shop"
    assert data["id"] == "1234567890"
    assert data["currency"] == "PLN"
    assert data["mcc_id"] == "9990358391"
    assert "safety" not in data
    assert "diagnostics" not in data


def test_build_account_data_light_no_mcc():
    data = build_account_data_light("1234567890", "Test Shop", "PLN")
    assert "mcc_id" not in data


# --- build_account_data with profile/safety ---

def test_build_account_data_with_profile():
    profile = {"goal": "ecommerce", "target_roas": 500, "onboarded_at": "2026-02-19"}
    safety = {"max_budget_change_pct": 30, "max_mutations_per_hour": 15,
              "blocked_campaigns": [], "require_confirm_above": 800}
    data = build_account_data(
        "1234567890", "Test", "PLN", [],
        profile=profile, safety=safety,
    )
    assert data["configured"] is True
    assert data["profile"] == profile
    assert data["safety"] == safety


# --- metrics_from_report ---

def test_metrics_from_report():
    """Konwersja OpeningReport → AccountMetrics bez dodatkowego API call."""
    report = OpeningReport(
        account_id="1234567890",
        name="Test Shop",
        currency="PLN",
        type_summaries=[
            CampaignTypeSummary(campaign_type="SEARCH", count=5, active=4, paused=1,
                                cost=8000, conversions=60, conv_value=25000),
            CampaignTypeSummary(campaign_type="SHOPPING", count=3, active=3, paused=0,
                                cost=5000, conversions=40, conv_value=18000),
        ],
        top_campaigns=[],
        medians={"med_cpa": 75.0, "med_roas": 400.0, "med_cpc": 2.0, "med_cost": 1000.0},
        obvious_issues=[],
        total_cost=13000.0,
        total_conversions=100.0,
        daily_avg_cost=433.33,
    )
    metrics = metrics_from_report(report)

    assert metrics.account_id == "1234567890"
    assert metrics.name == "Test Shop"
    assert metrics.currency == "PLN"
    assert metrics.campaigns_count == 8  # 5 + 3
    assert metrics.total_cost == 13000.0
    assert metrics.total_conversions == 100.0
    assert metrics.med_cpa == 75.0
    assert metrics.med_roas == 400.0
    assert metrics.med_cpc == 2.0
    assert metrics.med_cost == 1000.0


def test_metrics_from_report_empty():
    """Pusty raport → zerowe metryki."""
    report = OpeningReport(
        account_id="0000000000",
        name="Empty",
        currency="EUR",
    )
    metrics = metrics_from_report(report)

    assert metrics.campaigns_count == 0
    assert metrics.total_cost == 0
    assert metrics.med_cpa == 0
    assert metrics.med_roas == 0


# --- ecommerce CPA rule only with target ---

def test_ecommerce_no_cpa_when_target_none(sample_metrics):
    """Ecommerce bez target_cpa → brak reguły CPA za wysokie."""
    rules = generate_rules(sample_metrics, goal="ecommerce", target_roas=500, target_cpa=None)
    names = [r["name"] for r in rules]
    assert "CPA za wysokie" not in names


def test_ecommerce_cpa_when_target_set(sample_metrics):
    """Ecommerce z target_cpa → reguła CPA za wysokie obecna."""
    rules = generate_rules(sample_metrics, goal="ecommerce", target_roas=500, target_cpa=120)
    names = [r["name"] for r in rules]
    assert "CPA za wysokie" in names
    cpa_rule = next(r for r in rules if r["name"] == "CPA za wysokie")
    assert "120" in cpa_rule["condition"]
