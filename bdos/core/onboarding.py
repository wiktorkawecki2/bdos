"""Onboarding — logika dodawania kont (MCC + single)."""

import re
import statistics
from collections import defaultdict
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
        metrics.conversions_by_conversion_date,
        metrics.conversions_value_by_conversion_date,
        metrics.average_cpc,
        metrics.search_budget_lost_impression_share,
        segments.date
    FROM campaign
    WHERE segments.date DURING LAST_30_DAYS
      AND campaign.status != 'REMOVED'
      AND metrics.impressions > 0
    ORDER BY metrics.cost_micros DESC"""

    # Zbierz dane kampanii — agregacja per kampania (segments.date rozbija na wiersze dzienne)
    camp_agg: dict[str, dict] = {}  # name → aggregated data
    type_map: dict[str, CampaignTypeSummary] = {}
    for row in service.search(customer_id=account_id, query=gaql):
        m = row.metrics
        c = row.campaign
        cost = (m.cost_micros or 0) / 1_000_000
        conversions = m.conversions_by_conversion_date or 0
        conv_value = m.conversions_value_by_conversion_date or 0
        avg_cpc = (m.average_cpc or 0) / 1_000_000
        lost_is_budget = m.search_budget_lost_impression_share or 0

        name = c.name
        if name not in camp_agg:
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

            camp_agg[name] = {
                "name": name, "type": type_name,
                "status": "enabled" if is_enabled else "paused",
                "cost": 0, "conversions": 0, "conv_value": 0,
                "avg_cpc_sum": 0, "avg_cpc_count": 0,
                "lost_is_budget_max": 0,
                "_is_enabled": is_enabled, "_is_paused": is_paused,
            }

            # Typ kampanii — count raz per kampania
            if type_name not in type_map:
                type_map[type_name] = CampaignTypeSummary(campaign_type=type_name)
            ts = type_map[type_name]
            ts.count += 1
            if is_enabled:
                ts.active += 1
            if is_paused:
                ts.paused += 1

        agg = camp_agg[name]
        agg["cost"] += cost
        agg["conversions"] += conversions
        agg["conv_value"] += conv_value
        if avg_cpc > 0:
            agg["avg_cpc_sum"] += avg_cpc
            agg["avg_cpc_count"] += 1
        if lost_is_budget > agg["lost_is_budget_max"]:
            agg["lost_is_budget_max"] = lost_is_budget

        # Typ — kumuluj metryki
        ts = type_map[camp_agg[name]["type"]]
        ts.cost += cost
        ts.conversions += conversions
        ts.conv_value += conv_value

    # Finalizuj kampanie
    campaigns = []
    for agg in camp_agg.values():
        cost = agg["cost"]
        conv = agg["conversions"]
        conv_value = agg["conv_value"]
        avg_cpc = (agg["avg_cpc_sum"] / agg["avg_cpc_count"]) if agg["avg_cpc_count"] > 0 else 0
        campaigns.append({
            "name": agg["name"], "type": agg["type"], "status": agg["status"],
            "cost": round(cost, 2),
            "conversions": round(conv, 2),
            "conv_value": round(conv_value, 2),
            "cpa": round(cost / conv, 2) if conv > 0 else 0,
            "avg_cpc": round(avg_cpc, 2),
            "roas": round(conv_value / cost * 100, 0) if cost > 0 and conv_value > 0 else 0,
            "lost_is_budget": round(agg["lost_is_budget_max"], 1),
        })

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
        metrics.conversions_by_conversion_date,
        metrics.conversions_value_by_conversion_date,
        segments.date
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
                total_conversions += m.conversions_by_conversion_date or 0
                total_conv_value += m.conversions_value_by_conversion_date or 0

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

    require_confirm_above = mnożnik × średni dzienny koszt.
    Większe konto → niższy mnożnik (mniej tolerancji na duże budżety).
    Waluta nie ma znaczenia — mnożnik jest bezwymiarowy.
    """
    if daily_avg_cost <= 0:
        confirm = 500.0
    else:
        confirm = round(daily_avg_cost * 1.5, 2)

    return {
        "block_remove": True,
        "require_confirm_above": confirm,
        "min_budget": 0,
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
        "block_remove": True,
        "require_confirm_above": 500,
        "min_budget": 0,
    }
    return data


MONTH_NAMES_PL = {
    1: "styczeń", 2: "luty", 3: "marzec", 4: "kwiecień",
    5: "maj", 6: "czerwiec", 7: "lipiec", 8: "sierpień",
    9: "wrzesień", 10: "październik", 11: "listopad", 12: "grudzień",
}

MONTH_NAMES_SHORT = {
    1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI",
    7: "VII", 8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII",
}


@dataclass
class SeasonalityResult:
    """Wynik analizy sezonowości."""
    months_analyzed: int  # ile miesięcy danych
    monthly_data: list[dict]  # [{month: "2024-01", cost: ..., conv: ..., value: ..., roas: ...}]
    by_month: dict  # {1: {avg_cost, avg_value, avg_roas, index}, 2: ...}  index = vs średnia roczna
    peak_months: list[int]  # miesiące powyżej 120% średniej (np. [11, 12])
    low_months: list[int]   # miesiące poniżej 80% średniej (np. [2, 3])
    notes: str  # opis sezonowości gotowy do wklejenia w profile.notes
    has_seasonality: bool  # czy wykryto wyraźną sezonowość
    last_year_monthly: dict[int, float] = field(default_factory=dict)  # {1: 15000, ...} conv_value per miesiąc z poprzedniego roku


def detect_seasonality(
    account_id: str,
    credentials: Credentials,
    mcc_id: str | None = None,
    months: int = 36,
) -> SeasonalityResult:
    """Wykrywa sezonowość na koncie na podstawie danych historycznych.

    Pobiera dane dzienne za `months` miesięcy, agreguje po miesiącu kalendarzowym,
    następnie oblicza indeks sezonowy (wartość konwersji w danym miesiącu roku vs średnia).

    Args:
        account_id: ID konta Google Ads
        credentials: dane uwierzytelniające
        mcc_id: ID MCC (opcjonalne)
        months: ile miesięcy historii analizować (domyślnie 36, max 3 lata)

    Returns:
        SeasonalityResult z pełną analizą
    """
    from datetime import date as _date, timedelta

    ga_client = _build_client(credentials, mcc_id)
    service = ga_client.get_service("GoogleAdsService")

    end_date = _date.today() - timedelta(days=1)  # wczoraj
    start_date = end_date - timedelta(days=months * 31)
    date_from = start_date.strftime("%Y-%m-%d")
    date_to = end_date.strftime("%Y-%m-%d")

    gaql = f"""SELECT
        metrics.cost_micros,
        metrics.conversions_by_conversion_date,
        metrics.conversions_value_by_conversion_date,
        segments.date
    FROM campaign
    WHERE segments.date BETWEEN '{date_from}' AND '{date_to}'
      AND campaign.status != 'REMOVED'
      AND metrics.cost_micros > 0"""

    # Agregacja per miesiąc kalendarzowy (YYYY-MM)
    monthly_agg: dict[str, dict] = defaultdict(
        lambda: {"cost": 0, "conversions": 0, "conv_value": 0}
    )

    for row in service.search(customer_id=account_id, query=gaql):
        m = row.metrics
        date_str = row.segments.date
        month_key = str(date_str)[:7]  # "2024-11"
        monthly_agg[month_key]["cost"] += (m.cost_micros or 0) / 1_000_000
        monthly_agg[month_key]["conversions"] += m.conversions_by_conversion_date or 0
        monthly_agg[month_key]["conv_value"] += m.conversions_value_by_conversion_date or 0

    # Lista miesięcy posortowana chronologicznie
    monthly_data = []
    for mk in sorted(monthly_agg.keys()):
        d = monthly_agg[mk]
        roas = (d["conv_value"] / d["cost"] * 100) if d["cost"] > 0 else 0
        monthly_data.append({
            "month": mk,
            "cost": round(d["cost"], 0),
            "conversions": round(d["conversions"], 0),
            "conv_value": round(d["conv_value"], 0),
            "roas": round(roas, 0),
        })

    # Pomiń bieżący (niepełny) miesiąc z analizy indeksów
    full_months = monthly_data[:-1] if len(monthly_data) > 1 else monthly_data

    # Średnia wartość konwersji per miesiąc roku (1-12)
    month_of_year: dict[int, list[float]] = defaultdict(list)
    month_of_year_cost: dict[int, list[float]] = defaultdict(list)
    month_of_year_roas: dict[int, list[float]] = defaultdict(list)

    for md in full_months:
        m_num = int(md["month"].split("-")[1])
        month_of_year[m_num].append(md["conv_value"])
        month_of_year_cost[m_num].append(md["cost"])
        month_of_year_roas[m_num].append(md["roas"])

    # Średnia roczna wartość konwersji (per miesiąc)
    all_values = [md["conv_value"] for md in full_months]
    avg_monthly_value = statistics.mean(all_values) if all_values else 0

    # Indeks per miesiąc roku
    by_month: dict[int, dict] = {}
    for m_num in sorted(month_of_year.keys()):
        avg_val = statistics.mean(month_of_year[m_num])
        avg_cost = statistics.mean(month_of_year_cost[m_num])
        avg_roas = statistics.mean(month_of_year_roas[m_num])
        index = round(avg_val / avg_monthly_value * 100, 0) if avg_monthly_value > 0 else 100
        by_month[m_num] = {
            "avg_cost": round(avg_cost, 0),
            "avg_value": round(avg_val, 0),
            "avg_roas": round(avg_roas, 0),
            "index": index,  # 100 = średnia, 150 = o 50% powyżej
        }

    # Szczyty i dołki
    peak_months = [m for m, d in by_month.items() if d["index"] >= 120]
    low_months = [m for m, d in by_month.items() if d["index"] <= 80]
    has_seasonality = len(peak_months) > 0 or len(low_months) > 0

    # Generuj opis tekstowy
    notes = _build_seasonality_notes(by_month, peak_months, low_months, has_seasonality)

    # Wyodrębnij dane z poprzedniego roku (conv_value per miesiąc)
    prev_year = (end_date.year - 1)
    prev_year_prefix = str(prev_year)
    last_year_monthly: dict[int, float] = {}
    for md in full_months:
        if md["month"].startswith(prev_year_prefix):
            m_num = int(md["month"].split("-")[1])
            last_year_monthly[m_num] = md["conv_value"]

    return SeasonalityResult(
        months_analyzed=len(full_months),
        monthly_data=monthly_data,
        by_month=by_month,
        peak_months=sorted(peak_months),
        low_months=sorted(low_months),
        notes=notes,
        has_seasonality=has_seasonality,
        last_year_monthly=last_year_monthly,
    )


def _build_seasonality_notes(
    by_month: dict[int, dict],
    peak_months: list[int],
    low_months: list[int],
    has_seasonality: bool,
) -> str:
    """Buduje czytelny opis sezonowości do profile.notes."""
    if not has_seasonality:
        return "Brak wyraźnej sezonowości — stabilna sprzedaż przez cały rok."

    parts = ["Sezonowość roczna:"]

    if peak_months:
        peak_names = ", ".join(MONTH_NAMES_SHORT[m] for m in sorted(peak_months))
        peak_indices = [f"{MONTH_NAMES_SHORT[m]} {by_month[m]['index']:.0f}%"
                        for m in sorted(peak_months)]
        parts.append(f"SZCZYT {peak_names} (indeks: {', '.join(peak_indices)})")

    if low_months:
        low_names = ", ".join(MONTH_NAMES_SHORT[m] for m in sorted(low_months))
        low_indices = [f"{MONTH_NAMES_SHORT[m]} {by_month[m]['index']:.0f}%"
                       for m in sorted(low_months)]
        parts.append(f"DOŁEK {low_names} (indeks: {', '.join(low_indices)})")

    # Dodaj pełny rozkład miesięczny
    monthly_line = "Indeks miesięczny: " + ", ".join(
        f"{MONTH_NAMES_SHORT[m]} {by_month[m]['index']:.0f}%"
        for m in sorted(by_month.keys())
    )
    parts.append(monthly_line)

    return " ".join(parts)


@dataclass
class SeasonalityInsight:
    """Pojedynczy insight sezonowy."""
    severity: str  # "high" | "medium" | "info"
    message: str
    action: str  # sugerowana akcja


def get_seasonality_insights(
    seasonality_index: dict[str, float],
    current_month: int | None = None,
    yoy_data: dict | None = None,
    last_year_monthly: dict[str, float] | None = None,
) -> list[SeasonalityInsight]:
    """Generuje insighty sezonowe z 4 perspektyw — WSZYSTKIE oparte o dane z poprzedniego roku.

    4 perspektywy:
    1. Ranking — który to był miesiąc w zeszłym roku (najsłabszy, najlepszy, X-ty)
    2. Vs poprzedni miesiąc — jak wyglądała zmiana w zeszłym roku
    3. Lookahead — co było dalej w zeszłym roku
    4. Rok do roku — bieżący miesiąc vs ten sam miesiąc rok temu (wymaga yoy_data)

    Args:
        seasonality_index: {"1": 99, "2": 77, ...} indeks per miesiąc (100=średnia) — do detekcji szczytów/dołków
        current_month: bieżący miesiąc (1-12), domyślnie z daty systemowej
        yoy_data: opcjonalnie {"current_value": X, "previous_value": Y} — wartość
                  konwersji z bieżącego i zeszłorocznego tego samego miesiąca
        last_year_monthly: {"1": 15000, "2": 21000, ...} — wartość konwersji per miesiąc
                          z poprzedniego roku. Klucze to miesiące 1-12, wartości to conv_value.

    Returns:
        Lista SeasonalityInsight
    """
    from datetime import date as _date

    if not seasonality_index:
        return []

    if current_month is None:
        current_month = _date.today().month

    prev_year = _date.today().year - 1

    # Normalizuj indeksy na int
    idx: dict[int, float] = {}
    for k, v in seasonality_index.items():
        idx[int(k)] = float(v)

    if not idx or len(idx) < 6:
        return []

    # Normalizuj last_year_monthly na int klucze
    ly: dict[int, float] = {}
    if last_year_monthly:
        for k, v in last_year_monthly.items():
            ly[int(k)] = float(v)

    insights: list[SeasonalityInsight] = []
    prev_month = (current_month - 2) % 12 + 1
    next_month = current_month % 12 + 1
    month2 = next_month % 12 + 1

    cn = MONTH_NAMES_PL.get(current_month, str(current_month))
    pn = MONTH_NAMES_PL.get(prev_month, str(prev_month))
    nn = MONTH_NAMES_PL.get(next_month, str(next_month))
    m2n = MONTH_NAMES_PL.get(month2, str(month2))

    # Flaga: czy mamy dane z poprzedniego roku
    has_ly = len(ly) >= 6

    # === 1. RANKING — na podstawie danych z zeszłego roku ===

    if has_ly:
        sorted_ly = sorted(ly.keys(), key=lambda m: ly[m], reverse=True)
        rank = sorted_ly.index(current_month) + 1 if current_month in sorted_ly else None
        total = len(sorted_ly)

        best_month = sorted_ly[0]
        best_name = MONTH_NAMES_PL.get(best_month, str(best_month))
        best_val = ly[best_month]
        current_ly_val = ly.get(current_month, 0)

        if rank and rank <= 2:
            severity = "high"
            if rank == 1:
                message = (f"W {prev_year} {cn} był najlepszym miesiącem "
                           f"(wartość konwersji: {current_ly_val:,.0f}).")
            else:
                message = (f"W {prev_year} {cn} był 2. najlepszym miesiącem "
                           f"(wartość: {current_ly_val:,.0f}, najlepszy {best_name}: {best_val:,.0f}).")
            action = ("Wyniki powinny być najlepsze w roku. "
                      "Jeśli ROAS/konwersje nie rosną — to sygnał do zbadania.")
        elif rank and rank >= total - 1:
            severity = "medium"
            if rank == total:
                message = (f"W {prev_year} {cn} był najsłabszym miesiącem "
                           f"(wartość: {current_ly_val:,.0f}, najlepszy {best_name}: {best_val:,.0f}).")
            else:
                message = (f"W {prev_year} {cn} był 2. najsłabszym miesiącem "
                           f"(wartość: {current_ly_val:,.0f}, najlepszy {best_name}: {best_val:,.0f}).")
            action = ("Spadki ROAS i konwersji w tym okresie wynikają z niższego popytu, "
                      "niekoniecznie z problemów na koncie.")
        elif rank:
            severity = "info"
            message = (f"W {prev_year} {cn} był {rank}. z {total} miesięcy "
                       f"(wartość: {current_ly_val:,.0f}, najlepszy {best_name}: {best_val:,.0f}).")
            action = ""
        else:
            severity = "info"
            message = f"Brak danych z {prev_year} dla miesiąca {cn}."
            action = ""

        insights.append(SeasonalityInsight(severity=severity, message=message, action=action))

    else:
        # Fallback na indeksy gdy brak danych z poprzedniego roku
        sorted_months = sorted(idx.keys(), key=lambda m: idx[m], reverse=True)
        rank = sorted_months.index(current_month) + 1
        total = len(sorted_months)
        current_idx = idx.get(current_month, 100)

        if rank <= 2:
            severity = "high"
            message = f"{cn} to historycznie {rank}. najlepszy miesiąc w roku."
            action = "Wyniki powinny być najlepsze w roku."
        elif rank >= total - 1:
            severity = "medium"
            message = f"{cn} to historycznie {rank}. z {total} miesięcy pod względem sprzedaży."
            action = "Słabszy okres — spadki wynikają z sezonowości."
        else:
            severity = "info"
            message = f"{cn} to historycznie {rank}. z {total} miesięcy pod względem sprzedaży."
            action = ""

        insights.append(SeasonalityInsight(severity=severity, message=message, action=action))

    # === 2. VS POPRZEDNI MIESIĄC — dane z zeszłego roku ===

    if has_ly and current_month in ly and prev_month in ly:
        curr_val = ly[current_month]
        prev_val = ly[prev_month]
        if prev_val > 0:
            pct = (curr_val - prev_val) / prev_val * 100
            if abs(pct) > 10:
                direction = "wzrosła" if pct > 0 else "spadła"
                insights.append(SeasonalityInsight(
                    severity="info",
                    message=(f"W {prev_year} sprzedaż w {cn} {direction} o {abs(pct):.0f}% vs {pn} "
                             f"({curr_val:,.0f} vs {prev_val:,.0f})."),
                    action="" if pct > 0 else "Spadek sezonowy — nie musi oznaczać problemu na koncie.",
                ))

    # === 3. LOOKAHEAD — co było dalej w zeszłym roku ===

    if has_ly and current_month in ly and next_month in ly:
        curr_val = ly[current_month]
        next_val = ly[next_month]
        if curr_val > 0:
            pct = (next_val - curr_val) / curr_val * 100
            if pct >= 30:
                insights.append(SeasonalityInsight(
                    severity="high",
                    message=(f"W {prev_year} sprzedaż w {nn} wzrosła o {pct:.0f}% vs {cn} "
                             f"({next_val:,.0f} vs {curr_val:,.0f})."),
                    action=(f"Zmiany strategii/biddingu wymagają 7-14 dni learning period. "
                            f"Warto przygotować kampanie teraz na {nn}."),
                ))
            elif pct <= -25:
                insights.append(SeasonalityInsight(
                    severity="medium",
                    message=(f"W {prev_year} sprzedaż w {nn} spadła o {abs(pct):.0f}% vs {cn} "
                             f"({next_val:,.0f} vs {curr_val:,.0f})."),
                    action="Spadek wyników będzie wynikał z sezonowości, nie z pogorszenia kampanii.",
                ))

    # Lookahead +2 miesiące (jeśli +1 nie był sygnałem)
    if has_ly and month2 in ly and current_month in ly:
        curr_val = ly[current_month]
        m2_val = ly[month2]
        next_val = ly.get(next_month, 0)
        if curr_val > 0 and next_val > 0:
            pct_m2 = (m2_val - curr_val) / curr_val * 100
            pct_next = (next_val - curr_val) / curr_val * 100
            # Pokaż tylko jeśli +1 nie był już dużym skokiem i +2 jest znaczący
            if pct_m2 >= 40 and pct_next < 30:
                insights.append(SeasonalityInsight(
                    severity="info",
                    message=(f"W {prev_year} za 2 miesiące ({m2n}) sprzedaż wzrosła o {pct_m2:.0f}% "
                             f"vs {cn} ({m2_val:,.0f} vs {curr_val:,.0f})."),
                    action="Czas na przygotowania — zmiany biddingu i budżetów potrzebują czasu.",
                ))

    # === 4. ROK DO ROKU (bieżące dane vs zeszły rok) ===

    if yoy_data:
        curr_val = yoy_data.get("current_value", 0)
        prev_val = yoy_data.get("previous_value", 0)
        if prev_val > 0 and curr_val > 0:
            yoy_pct = (curr_val - prev_val) / prev_val * 100
            if yoy_pct > 0:
                insights.append(SeasonalityInsight(
                    severity="info",
                    message=(f"{cn} {_date.today().year} vs {cn} {prev_year}: "
                             f"wartość konwersji +{yoy_pct:.0f}% ({curr_val:,.0f} vs {prev_val:,.0f})."),
                    action="Konto rośnie rok do roku.",
                ))
            else:
                insights.append(SeasonalityInsight(
                    severity="medium",
                    message=(f"{cn} {_date.today().year} vs {cn} {prev_year}: "
                             f"wartość konwersji {yoy_pct:.0f}% ({curr_val:,.0f} vs {prev_val:,.0f})."),
                    action="Konto spada rok do roku — warto zbadać przyczyny.",
                ))

    # Sortuj: high → medium → info
    order = {"high": 0, "medium": 1, "info": 2}
    insights.sort(key=lambda i: order.get(i.severity, 9))

    return insights
