"""Onboarding — logika dodawania kont (MCC + single)."""

import re
import statistics
from dataclasses import dataclass, field

from google.ads.googleads.client import GoogleAdsClient as _GoogleAdsClient

from gads.core.registry import Credentials


@dataclass
class AccountMetrics:
    """Metryki konta z 30 dni."""
    account_id: str
    name: str
    currency: str
    campaigns_count: int
    total_cost: float
    total_conversions: float
    med_cpa: float
    med_roas: float
    med_cpc: float
    med_cost: float


@dataclass
class OnboardingResult:
    """Wynik onboardingu jednego konta."""
    alias: str
    account_data: dict
    metrics: AccountMetrics
    rules: list[dict]
    error: str | None = None


@dataclass
class MccInfo:
    """Dane kont pod MCC."""
    mcc_id: str
    accounts: list[dict] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)


def _build_client(credentials: Credentials, mcc_id: str | None = None) -> _GoogleAdsClient:
    config = {
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "refresh_token": credentials.refresh_token,
        "developer_token": credentials.developer_token,
        "use_proto_plus": False,
    }
    if mcc_id:
        config["login_customer_id"] = mcc_id
    return _GoogleAdsClient.load_from_dict(config)


def make_alias(name: str) -> str:
    """Generuje alias z nazwy konta."""
    alias = re.sub(r"\s*\|.*$", "", name).strip().lower()
    alias = re.sub(r"[^a-z0-9\-.]", "-", alias)
    alias = re.sub(r"-+", "-", alias).strip("-")
    return alias


@dataclass
class AccountInfo:
    """Podstawowe dane konta z API."""
    account_id: str
    name: str
    currency: str


def fetch_account_info(
    account_id: str,
    credentials: Credentials,
    mcc_id: str | None = None,
) -> AccountInfo:
    """Pobiera nazwę i walutę konta z Google Ads API."""
    ga_client = _build_client(credentials, mcc_id)
    service = ga_client.get_service("GoogleAdsService")

    gaql = """SELECT
        customer.descriptive_name,
        customer.currency_code
    FROM customer
    LIMIT 1"""

    for row in service.search(customer_id=account_id, query=gaql):
        return AccountInfo(
            account_id=account_id,
            name=row.customer.descriptive_name,
            currency=row.customer.currency_code,
        )

    return AccountInfo(account_id=account_id, name=account_id, currency="PLN")


def list_mcc_accounts(mcc_id: str, credentials: Credentials) -> MccInfo:
    """Pobiera listę kont klientów i etykiet z MCC."""
    ga_client = _build_client(credentials, mcc_id)
    service = ga_client.get_service("GoogleAdsService")

    # Etykiety
    label_map: dict[str, str] = {}
    label_resp = service.search(
        customer_id=mcc_id,
        query="SELECT label.name, label.resource_name FROM label",
    )
    for row in label_resp:
        label_map[row.label.resource_name] = row.label.name

    # Konta klientów
    gaql = """SELECT
        customer_client.id,
        customer_client.descriptive_name,
        customer_client.currency_code,
        customer_client.applied_labels
    FROM customer_client
    WHERE customer_client.status = 'ENABLED'
      AND customer_client.manager = false"""

    accounts = []
    for row in service.search(customer_id=mcc_id, query=gaql):
        cc = row.customer_client
        raw_labels = list(cc.applied_labels) if cc.applied_labels else []
        label_names = [label_map.get(l, l) for l in raw_labels]
        accounts.append({
            "id": str(cc.id),
            "name": cc.descriptive_name,
            "currency": cc.currency_code,
            "labels": label_names,
        })

    return MccInfo(mcc_id=mcc_id, accounts=accounts, labels=label_map)


def fetch_account_metrics(
    account_id: str,
    name: str,
    currency: str,
    credentials: Credentials,
    mcc_id: str | None = None,
) -> AccountMetrics:
    """Pobiera kampanie z 30 dni i liczy mediany."""
    ga_client = _build_client(credentials, mcc_id)
    service = ga_client.get_service("GoogleAdsService")

    gaql = """SELECT
        campaign.name,
        metrics.impressions,
        metrics.clicks,
        metrics.cost_micros,
        metrics.conversions,
        metrics.conversions_value,
        metrics.average_cpc,
        metrics.cost_per_conversion,
        metrics.search_budget_lost_impression_share
    FROM campaign
    WHERE segments.date DURING LAST_30_DAYS
      AND campaign.status != 'REMOVED'
      AND metrics.impressions > 0
    ORDER BY metrics.cost_micros DESC"""

    campaigns = []
    for row in service.search(customer_id=account_id, query=gaql):
        m = row.metrics
        cost = (m.cost_micros or 0) / 1_000_000
        conversions = m.conversions or 0
        conv_value = m.conversions_value or 0
        cpa = (m.cost_per_conversion or 0) / 1_000_000
        avg_cpc = (m.average_cpc or 0) / 1_000_000

        campaigns.append({
            "cost": round(cost, 2),
            "conversions": round(conversions, 2),
            "conv_value": round(conv_value, 2),
            "cpa": round(cpa, 2),
            "avg_cpc": round(avg_cpc, 2),
        })

    cpas = [c["cpa"] for c in campaigns if c["cpa"] > 0]
    costs = [c["cost"] for c in campaigns if c["cost"] > 0]
    avg_cpcs = [c["avg_cpc"] for c in campaigns if c["avg_cpc"] > 0]
    roas_list = [
        round(c["conv_value"] / c["cost"], 2)
        for c in campaigns
        if c["cost"] > 0 and c["conv_value"] > 0
    ]

    return AccountMetrics(
        account_id=account_id,
        name=name,
        currency=currency,
        campaigns_count=len(campaigns),
        total_cost=round(sum(c["cost"] for c in campaigns), 2),
        total_conversions=round(sum(c["conversions"] for c in campaigns), 2),
        med_cpa=round(statistics.median(cpas), 2) if cpas else 0,
        med_roas=round(statistics.median(roas_list), 2) if roas_list else 0,
        med_cpc=round(statistics.median(avg_cpcs), 2) if avg_cpcs else 0,
        med_cost=round(statistics.median(costs), 2) if costs else 0,
    )


def generate_rules(metrics: AccountMetrics) -> list[dict]:
    """Generuje reguły diagnostyczne na podstawie median."""
    rules: list[dict] = []
    cur = metrics.currency

    # CPA > 2x mediana
    if metrics.med_cpa > 0:
        cpa_limit = round(metrics.med_cpa * 2, 2)
        rules.append({
            "name": "CPA za wysokie",
            "entity": "campaigns",
            "condition": f"cpa > {cpa_limit}",
            "severity": "high",
            "message": f"Kampania {{name}} - CPA {{cpa}} {cur} przekracza limit {cpa_limit} {cur}",
        })

    # Frazy bez konwersji
    search_cost_limit = max(round(metrics.med_cpa * 1.5, 2), 30) if metrics.med_cpa > 0 else max(round(metrics.med_cost * 0.3, 2), 30)
    rules.append({
        "name": "Marnowanie na frazy",
        "entity": "search_terms",
        "condition": f"cost > {search_cost_limit} AND conversions = 0",
        "severity": "high",
        "message": f"Fraza \"{{term}}\" - {{cost}} {cur} wydane, 0 konwersji",
    })

    # Lost IS budget > 15%
    rules.append({
        "name": "Ograniczenie budzetowe",
        "entity": "campaigns",
        "condition": "search_lost_is_budget > 15",
        "severity": "medium",
        "message": "Kampania {name} traci {search_lost_is_budget}% IS przez budzet",
    })

    # QS < 4
    if metrics.med_cpc > 0:
        qs_cost_limit = round(metrics.med_cpc * 20, 2)
        rules.append({
            "name": "Niski Quality Score",
            "entity": "keywords",
            "condition": f"quality_score < 4 AND cost > {qs_cost_limit}",
            "severity": "medium",
            "message": f"Slowo \"{{keyword}}\" QS={{quality_score}}, wydatki {{cost}} {cur}",
        })

    # CPA wzrost > 25%
    rules.append({
        "name": "CPA rosnie",
        "entity": "campaigns",
        "condition": "cpa_change_pct > 25",
        "compare": "previous_period",
        "severity": "medium",
        "message": "Kampania {name} - CPA wzroslo o {cpa_change_pct}%",
    })

    # ROAS < 0.5x mediana
    if metrics.med_roas > 0:
        roas_limit = round(metrics.med_roas * 0.5, 2)
        min_cost = max(round(metrics.med_cost * 0.5, 2), 100)
        rules.append({
            "name": "ROAS ponizej progu",
            "entity": "campaigns",
            "condition": f"roas < {roas_limit} AND cost > {min_cost}",
            "severity": "medium",
            "message": f"Kampania {{name}} - ROAS {{roas}} (prog: {roas_limit})",
        })

    return rules


def build_account_data(
    account_id: str,
    name: str,
    currency: str,
    rules: list[dict],
    mcc_id: str | None = None,
) -> dict:
    """Składa dict gotowy do registry.save_account()."""
    data: dict = {
        "name": name,
        "id": account_id,
        "currency": currency,
    }
    if mcc_id:
        data["mcc_id"] = mcc_id
    data["rules"] = rules
    data["diagnostics"] = {
        "default_days": 14,
        "compare_period": "week",
        "ignore_paused": True,
        "min_spend_threshold": 10,
    }
    data["safety"] = {
        "max_budget_change_pct": 50,
        "max_mutations_per_hour": 20,
        "blocked_campaigns": [],
        "require_confirm_above": 500,
    }
    return data


def onboard_single(
    account_id: str,
    credentials: Credentials,
    mcc_id: str | None = None,
    name: str | None = None,
    currency: str | None = None,
    alias: str | None = None,
) -> OnboardingResult:
    """Pełny onboarding jednego konta. Nazwa i waluta pobierane z API jeśli nie podane."""
    # Auto-detect name/currency jeśli nie podane
    if not name or not currency:
        try:
            info = fetch_account_info(account_id, credentials, mcc_id)
            name = name or info.name
            currency = currency or info.currency
        except Exception:
            name = name or account_id
            currency = currency or "PLN"

    alias = alias or make_alias(name)

    try:
        metrics = fetch_account_metrics(account_id, name, currency, credentials, mcc_id)
        rules = generate_rules(metrics)
        account_data = build_account_data(account_id, name, currency, rules, mcc_id)
        return OnboardingResult(
            alias=alias,
            account_data=account_data,
            metrics=metrics,
            rules=rules,
        )
    except Exception as e:
        # Fallback: domyślne reguły
        metrics = AccountMetrics(
            account_id=account_id, name=name, currency=currency,
            campaigns_count=0, total_cost=0, total_conversions=0,
            med_cpa=0, med_roas=0, med_cpc=0, med_cost=0,
        )
        rules = generate_rules(metrics)
        account_data = build_account_data(account_id, name, currency, rules, mcc_id)
        return OnboardingResult(
            alias=alias,
            account_data=account_data,
            metrics=metrics,
            rules=rules,
            error=str(e),
        )


def onboard_mcc_batch(
    mcc_id: str,
    account_ids: list[str],
    credentials: Credentials,
    mcc_info: MccInfo,
) -> list[OnboardingResult]:
    """Onboarding wielu kont pod MCC."""
    account_map = {a["id"]: a for a in mcc_info.accounts}
    results = []

    for aid in account_ids:
        acc = account_map.get(aid, {})
        name = acc.get("name", aid)
        currency = acc.get("currency", "PLN")
        result = onboard_single(aid, name, currency, credentials, mcc_id)
        results.append(result)

    return results
