"""Onboarding — logika dodawania kont (MCC + single)."""

import re
import statistics
from dataclasses import dataclass, field

from google.ads.googleads.client import GoogleAdsClient as _GoogleAdsClient

from bdos.core.registry import Credentials, AccountProfile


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
class MccInfo:
    """Dane kont pod MCC."""
    mcc_id: str
    accounts: list[dict] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)


@dataclass
class CampaignTypeSummary:
    """Podsumowanie per typ kampanii."""
    campaign_type: str
    count: int = 0
    active: int = 0
    paused: int = 0
    cost: float = 0
    conversions: float = 0
    conv_value: float = 0


@dataclass
class OpeningReport:
    """Raport otwarcia konta — przegląd struktury i top kampanii."""
    account_id: str
    name: str
    currency: str
    type_summaries: list[CampaignTypeSummary] = field(default_factory=list)
    top_campaigns: list[dict] = field(default_factory=list)
    medians: dict = field(default_factory=dict)  # med_cpa, med_roas, med_cpc, med_cost
    obvious_issues: list[str] = field(default_factory=list)
    total_cost: float = 0
    total_conversions: float = 0
    daily_avg_cost: float = 0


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


def fetch_opening_report(
    account_id: str,
    credentials: Credentials,
    mcc_id: str | None = None,
) -> OpeningReport:
    """Raport otwarcia — struktura konta, top kampanie, oczywiste problemy (30 dni)."""
    ga_client = _build_client(credentials, mcc_id)
    service = ga_client.get_service("GoogleAdsService")

    gaql = """SELECT
        campaign.name,
        campaign.status,
        campaign.advertising_channel_type,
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

    # Zbierz dane kampanii
    campaigns = []
    type_map: dict[str, CampaignTypeSummary] = {}
    for row in service.search(customer_id=account_id, query=gaql):
        m = row.metrics
        c = row.campaign
        cost = (m.cost_micros or 0) / 1_000_000
        conversions = m.conversions or 0
        conv_value = m.conversions_value or 0
        cpa = (m.cost_per_conversion or 0) / 1_000_000
        avg_cpc = (m.average_cpc or 0) / 1_000_000
        lost_is_budget = m.search_budget_lost_impression_share or 0

        # Status: 2=ENABLED, 3=PAUSED w protobuf
        status_val = c.status
        is_enabled = (status_val == 2) if isinstance(status_val, int) else str(status_val).upper() == "ENABLED"
        is_paused = (status_val == 3) if isinstance(status_val, int) else str(status_val).upper() == "PAUSED"

        # Typ kampanii
        ch_type = c.advertising_channel_type
        type_name = str(ch_type) if not isinstance(ch_type, int) else {
            2: "SEARCH", 3: "DISPLAY", 4: "SHOPPING", 6: "VIDEO",
            7: "MULTI_CHANNEL", 8: "LOCAL", 9: "SMART", 10: "PERFORMANCE_MAX",
        }.get(ch_type, f"OTHER({ch_type})")

        camp_data = {
            "name": c.name,
            "type": type_name,
            "status": "enabled" if is_enabled else "paused",
            "cost": round(cost, 2),
            "conversions": round(conversions, 2),
            "conv_value": round(conv_value, 2),
            "cpa": round(cpa, 2),
            "avg_cpc": round(avg_cpc, 2),
            "roas": round(conv_value / cost * 100, 0) if cost > 0 and conv_value > 0 else 0,
            "lost_is_budget": round(lost_is_budget, 1) if lost_is_budget else 0,
        }
        campaigns.append(camp_data)

        # Aggreguj per typ
        if type_name not in type_map:
            type_map[type_name] = CampaignTypeSummary(campaign_type=type_name)
        ts = type_map[type_name]
        ts.count += 1
        if is_enabled:
            ts.active += 1
        if is_paused:
            ts.paused += 1
        ts.cost += cost
        ts.conversions += conversions
        ts.conv_value += conv_value

    # Mediany (tylko kampanie z kosztami)
    cpas = [c["cpa"] for c in campaigns if c["cpa"] > 0]
    costs = [c["cost"] for c in campaigns if c["cost"] > 0]
    avg_cpcs = [c["avg_cpc"] for c in campaigns if c["avg_cpc"] > 0]
    roas_list = [c["roas"] for c in campaigns if c["roas"] > 0]

    medians = {
        "med_cpa": round(statistics.median(cpas), 2) if cpas else 0,
        "med_roas": round(statistics.median(roas_list), 0) if roas_list else 0,
        "med_cpc": round(statistics.median(avg_cpcs), 2) if avg_cpcs else 0,
        "med_cost": round(statistics.median(costs), 2) if costs else 0,
    }

    total_cost = sum(c["cost"] for c in campaigns)
    total_conv = sum(c["conversions"] for c in campaigns)

    # Top 5 po wydatkach (tylko aktywne)
    active_camps = [c for c in campaigns if c["status"] == "enabled"]
    top_campaigns = active_camps[:5]

    # Oczywiste problemy
    issues = []
    for c in campaigns:
        if c["status"] == "enabled" and c["lost_is_budget"] > 30:
            issues.append(f"{c['name']} — traci {c['lost_is_budget']}% IS przez budżet")
    if medians["med_cpa"] > 0:
        for c in campaigns:
            if c["status"] == "enabled" and c["cpa"] > medians["med_cpa"] * 3 and c["cost"] > 100:
                issues.append(f"{c['name']} — CPA {c['cpa']:.0f} (3x powyżej mediany {medians['med_cpa']:.0f})")
    total_active = sum(ts.active for ts in type_map.values())
    total_paused = sum(ts.paused for ts in type_map.values())
    if total_paused > total_active and total_active > 0:
        issues.append(f"Więcej wstrzymanych ({total_paused}) niż aktywnych ({total_active}) kampanii")

    # Pobierz info o koncie
    try:
        info = fetch_account_info(account_id, credentials, mcc_id)
        acc_name = info.name
        acc_currency = info.currency
    except Exception:
        acc_name = account_id
        acc_currency = "PLN"

    return OpeningReport(
        account_id=account_id,
        name=acc_name,
        currency=acc_currency,
        type_summaries=sorted(type_map.values(), key=lambda t: t.cost, reverse=True),
        top_campaigns=top_campaigns,
        medians=medians,
        obvious_issues=issues,
        total_cost=round(total_cost, 2),
        total_conversions=round(total_conv, 2),
        daily_avg_cost=round(total_cost / 30, 2),
    )


def enrich_accounts_with_metrics(
    accounts: list[dict],
    credentials: Credentials,
    mcc_id: str,
) -> list[dict]:
    """Wzbogaca listę kont z MCC o 30-dniowe metryki i sortuje po koszcie.

    Dla każdego konta robi lekkie zapytanie FROM customer (max 30 wierszy).
    Konta bez wydatków trafiają na koniec listy.

    Zwraca nową listę dictów z dodanymi kluczami:
      cost_30d, clicks_30d, conversions_30d, conv_value_30d
    """
    ga_client = _build_client(credentials, mcc_id)
    service = ga_client.get_service("GoogleAdsService")

    gaql = """SELECT
        metrics.cost_micros,
        metrics.clicks,
        metrics.conversions,
        metrics.conversions_value
    FROM customer
    WHERE segments.date DURING LAST_30_DAYS"""

    enriched = []
    for acc in accounts:
        account_id = acc["id"]
        try:
            total_cost = 0
            total_clicks = 0
            total_conversions = 0.0
            total_conv_value = 0.0

            for row in service.search(customer_id=account_id, query=gaql):
                m = row.metrics
                total_cost += (m.cost_micros or 0) / 1_000_000
                total_clicks += m.clicks or 0
                total_conversions += m.conversions or 0
                total_conv_value += m.conversions_value or 0

            enriched.append({
                **acc,
                "cost_30d": round(total_cost, 2),
                "clicks_30d": total_clicks,
                "conversions_30d": round(total_conversions, 1),
                "conv_value_30d": round(total_conv_value, 2),
            })
        except Exception:
            # Konto niedostępne — dodaj z zerami
            enriched.append({
                **acc,
                "cost_30d": 0,
                "clicks_30d": 0,
                "conversions_30d": 0,
                "conv_value_30d": 0,
            })

    enriched.sort(key=lambda a: a["cost_30d"], reverse=True)
    return enriched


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


def metrics_from_report(report: OpeningReport) -> AccountMetrics:
    """Konwertuje OpeningReport na AccountMetrics (bez dodatkowego zapytania API).

    Preferuj tę funkcję gdy raport otwarcia jest już dostępny — oszczędza jedno
    wywołanie API.
    """
    return AccountMetrics(
        account_id=report.account_id,
        name=report.name,
        currency=report.currency,
        campaigns_count=sum(ts.count for ts in report.type_summaries),
        total_cost=report.total_cost,
        total_conversions=report.total_conversions,
        med_cpa=report.medians.get("med_cpa", 0),
        med_roas=report.medians.get("med_roas", 0),
        med_cpc=report.medians.get("med_cpc", 0),
        med_cost=report.medians.get("med_cost", 0),
    )


def fetch_account_metrics(
    account_id: str,
    name: str,
    currency: str,
    credentials: Credentials,
    mcc_id: str | None = None,
) -> AccountMetrics:
    """Pobiera kampanie z 30 dni i liczy mediany.

    Uwaga: jeśli masz już OpeningReport, użyj metrics_from_report(report)
    zamiast tego — oszczędza wywołanie API.
    """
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


def generate_rules(
    metrics: AccountMetrics,
    goal: str,
    target_cpa: float | None = None,
    target_roas: float | None = None,
) -> list[dict]:
    """Generuje reguły diagnostyczne na podstawie celu i targetów.

    goal: "ecommerce" | "lead_gen" | "brand" (wymagany)
    """
    if goal not in ("ecommerce", "lead_gen", "brand"):
        raise ValueError(f"Nieznany cel: {goal!r}. Dostępne: ecommerce, lead_gen, brand")

    cur = metrics.currency

    # --- Reguły uniwersalne (wszystkie cele) ---
    universal: list[dict] = []

    # Frazy bez konwersji
    search_cost_limit = max(round(metrics.med_cpa * 1.5, 2), 30) if metrics.med_cpa > 0 else max(round(metrics.med_cost * 0.3, 2), 30)
    universal.append({
        "name": "Marnowanie na frazy",
        "entity": "search_terms",
        "condition": f"cost > {search_cost_limit} AND conversions = 0",
        "severity": "high",
        "message": f"Fraza \"{{term}}\" — {{cost}} {cur} wydane, 0 konwersji",
    })

    # QS < 4
    if metrics.med_cpc > 0:
        qs_cost_limit = round(metrics.med_cpc * 20, 2)
        universal.append({
            "name": "Niski Quality Score",
            "entity": "keywords",
            "condition": f"quality_score < 4 AND cost > {qs_cost_limit}",
            "severity": "medium",
            "message": f"Słowo \"{{keyword}}\" QS={{quality_score}}, wydatki {{cost}} {cur}",
        })

    # Ograniczenie budżetowe (próg zależy od celu — brand ma 10%, reszta 15%)
    budget_is_threshold = 10 if goal == "brand" else 15
    budget_severity = "high" if goal == "brand" else "medium"
    universal.append({
        "name": "Ograniczenie budżetowe",
        "entity": "campaigns",
        "condition": f"search_lost_is_budget > {budget_is_threshold}",
        "severity": budget_severity,
        "message": "Kampania {name} traci {search_lost_is_budget}% IS przez budżet",
    })

    # --- Reguły zależne od celu ---

    if goal == "ecommerce":
        rules = _rules_ecommerce(metrics, cur, target_cpa, target_roas)
    elif goal == "lead_gen":
        rules = _rules_lead_gen(metrics, cur, target_cpa)
    else:  # brand
        rules = _rules_brand(metrics, cur, target_cpa)

    return rules + universal


def _rules_ecommerce(metrics: AccountMetrics, cur: str,
                     target_cpa: float | None, target_roas: float | None) -> list[dict]:
    """Reguły e-commerce: ROAS główny, CPA wspierający."""
    rules: list[dict] = []

    # ROAS poniżej celu
    roas_threshold = target_roas or (round(metrics.med_roas * 0.5, 2) if metrics.med_roas > 0 else 0)
    if roas_threshold > 0:
        min_cost = max(round(metrics.med_cost * 0.5, 2), 100)
        rules.append({
            "name": "ROAS poniżej celu",
            "entity": "campaigns",
            "condition": f"roas < {roas_threshold} AND cost > {min_cost}",
            "severity": "high",
            "message": f"Kampania {{name}} — ROAS {{roas}}% (cel: {roas_threshold:.0f}%)",
        })

    # CPA jako supporting metric — tylko gdy user podał target
    if target_cpa:
        rules.append({
            "name": "CPA za wysokie",
            "entity": "campaigns",
            "condition": f"cpa > {target_cpa}",
            "severity": "medium",
            "message": f"Kampania {{name}} — CPA {{cpa}} {cur} (limit: {target_cpa} {cur})",
        })

    # Spadek conv_value (trend)
    rules.append({
        "name": "Spadek wartości konwersji",
        "entity": "campaigns",
        "condition": "conv_value_change_pct < -20",
        "compare": "previous_period",
        "severity": "medium",
        "message": "Kampania {name} — wartość konwersji spadła o {conv_value_change_pct}%",
    })

    return rules


def _rules_lead_gen(metrics: AccountMetrics, cur: str,
                    target_cpa: float | None) -> list[dict]:
    """Reguły lead gen: CPA główny."""
    rules: list[dict] = []

    # CPA powyżej celu
    cpa_limit = target_cpa or (round(metrics.med_cpa * 2, 2) if metrics.med_cpa > 0 else 0)
    if cpa_limit > 0:
        rules.append({
            "name": "CPA powyżej celu",
            "entity": "campaigns",
            "condition": f"cpa > {cpa_limit}",
            "severity": "high",
            "message": f"Kampania {{name}} — CPA {{cpa}} {cur} (cel: {cpa_limit} {cur})",
        })

    # CPA rośnie (trend, próg 15%)
    rules.append({
        "name": "CPA rośnie",
        "entity": "campaigns",
        "condition": "cpa_change_pct > 15",
        "compare": "previous_period",
        "severity": "high",
        "message": "Kampania {name} — CPA wzrosło o {cpa_change_pct}%",
    })

    # Spadek conv_rate (trend)
    rules.append({
        "name": "Spadek konwersji",
        "entity": "campaigns",
        "condition": "conv_rate_change_pct < -20",
        "compare": "previous_period",
        "severity": "medium",
        "message": "Kampania {name} — Conv.Rate spadł o {conv_rate_change_pct}%",
    })

    return rules


def _rules_brand(metrics: AccountMetrics, cur: str,
                 target_cpa: float | None) -> list[dict]:
    """Reguły brand: IS i widoczność główne."""
    rules: list[dict] = []

    # Utrata IS przez ranking
    rules.append({
        "name": "Utrata IS przez ranking",
        "entity": "campaigns",
        "condition": "search_lost_is_rank > 10",
        "severity": "high",
        "message": "Kampania {name} traci {search_lost_is_rank}% IS przez ranking",
    })

    # Spadek IS (trend)
    rules.append({
        "name": "Spadek Impression Share",
        "entity": "campaigns",
        "condition": "impressions_change_pct < -15",
        "compare": "previous_period",
        "severity": "medium",
        "message": "Kampania {name} — impressions spadły o {impressions_change_pct}%",
    })

    # Spadek CTR (trend)
    rules.append({
        "name": "Spadek CTR",
        "entity": "campaigns",
        "condition": "ctr_change_pct < -15",
        "compare": "previous_period",
        "severity": "medium",
        "message": "Kampania {name} — CTR spadł o {ctr_change_pct}%",
    })

    # CPA jako safety net
    cpa_limit = target_cpa or (round(metrics.med_cpa * 2, 2) if metrics.med_cpa > 0 else 0)
    if cpa_limit > 0:
        rules.append({
            "name": "CPA safety net",
            "entity": "campaigns",
            "condition": f"cpa > {cpa_limit}",
            "severity": "medium",
            "message": f"Kampania {{name}} — CPA {{cpa}} {cur} (limit: {cpa_limit} {cur})",
        })

    return rules


def calculate_safety_limits(daily_avg_cost: float, currency: str = "PLN") -> dict:
    """Limity bezpieczeństwa skalowane do wielkości konta.

    Progi oparte o średnie dzienne wydatki (30 dni):
    - < 200 PLN/d → liberalne
    - 200–1000 PLN/d → umiarkowane
    - 1000–5000 PLN/d → ścisłe
    - > 5000 PLN/d → bardzo ścisłe
    """
    # Progi w PLN (EUR ≈ 4.5x)
    multiplier = 4.5 if currency == "EUR" else 1.0
    cost = daily_avg_cost * multiplier if currency != "PLN" else daily_avg_cost

    if cost < 200:
        return {
            "max_budget_change_pct": 50,
            "max_mutations_per_hour": 25,
            "blocked_campaigns": [],
            "require_confirm_above": round(300 / multiplier, 2),
        }
    elif cost < 1000:
        return {
            "max_budget_change_pct": 40,
            "max_mutations_per_hour": 20,
            "blocked_campaigns": [],
            "require_confirm_above": round(daily_avg_cost * 1.5, 2),
        }
    elif cost < 5000:
        return {
            "max_budget_change_pct": 30,
            "max_mutations_per_hour": 15,
            "blocked_campaigns": [],
            "require_confirm_above": round(daily_avg_cost * 1.0, 2),
        }
    else:
        return {
            "max_budget_change_pct": 20,
            "max_mutations_per_hour": 10,
            "blocked_campaigns": [],
            "require_confirm_above": round(daily_avg_cost * 0.5, 2),
        }


def build_account_data_light(
    account_id: str,
    name: str,
    currency: str,
    mcc_id: str | None = None,
) -> dict:
    """Lekki dict do registry — bez reguł, configured=False."""
    data: dict = {
        "name": name,
        "id": account_id,
        "currency": currency,
        "configured": False,
    }
    if mcc_id:
        data["mcc_id"] = mcc_id
    data["rules"] = []
    return data


def build_account_data(
    account_id: str,
    name: str,
    currency: str,
    rules: list[dict],
    mcc_id: str | None = None,
    profile: dict | None = None,
    safety: dict | None = None,
) -> dict:
    """Składa dict gotowy do registry.save_account()."""
    data: dict = {
        "name": name,
        "id": account_id,
        "currency": currency,
        "configured": True,
    }
    if mcc_id:
        data["mcc_id"] = mcc_id
    if profile:
        data["profile"] = profile
    data["rules"] = rules
    data["diagnostics"] = {
        "default_days": 14,
        "compare_period": "week",
        "ignore_paused": True,
        "min_spend_threshold": 10,
    }
    data["safety"] = safety or {
        "max_budget_change_pct": 50,
        "max_mutations_per_hour": 20,
        "blocked_campaigns": [],
        "require_confirm_above": 500,
    }
    return data


