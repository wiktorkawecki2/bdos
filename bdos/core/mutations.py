"""Gotowe funkcje mutacji Google Ads.

Claude wywołuje te funkcje z parametrami — nigdy nie dotyka surowego API.
Każda funkcja obsługuje proto-plus, enumy, temp resource names, etykiety,
safety checks, walidację i friendly errors wewnętrznie.
"""

import re
import logging
from datetime import date

from google.ads.googleads.errors import GoogleAdsException
from google.protobuf.field_mask_pb2 import FieldMask

# Proto-plus types — zweryfikowane importy
from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.campaign_budget_service import CampaignBudgetOperation
from google.ads.googleads.v23.services.types.campaign_service import CampaignOperation
from google.ads.googleads.v23.services.types.asset_group_service import AssetGroupOperation
from google.ads.googleads.v23.services.types.asset_group_listing_group_filter_service import (
    AssetGroupListingGroupFilterOperation,
)
from google.ads.googleads.v23.services.types.campaign_criterion_service import CampaignCriterionOperation
from google.ads.googleads.v23.services.types.ad_group_ad_service import AdGroupAdOperation
from google.ads.googleads.v23.services.types.label_service import LabelOperation
from google.ads.googleads.v23.services.types.campaign_label_service import CampaignLabelOperation

from google.ads.googleads.v23.resources.types.campaign_budget import CampaignBudget
from google.ads.googleads.v23.resources.types.campaign import Campaign
from google.ads.googleads.v23.resources.types.asset_group import AssetGroup
from google.ads.googleads.v23.resources.types.asset_group_listing_group_filter import (
    AssetGroupListingGroupFilter,
    ListingGroupFilterDimension,
)
from google.ads.googleads.v23.resources.types.campaign_criterion import CampaignCriterion
from google.ads.googleads.v23.resources.types.ad_group_ad import AdGroupAd
from google.ads.googleads.v23.resources.types.label import Label
from google.ads.googleads.v23.resources.types.campaign_label import CampaignLabel

from google.ads.googleads.v23.common.types.bidding import (
    MaximizeConversionValue,
    MaximizeConversions,
    ManualCpc,
    TargetImpressionShare,
)
from google.ads.googleads.v23.common.types.criteria import KeywordInfo
from google.ads.googleads.v23.common.types.ad_type_infos import (
    ResponsiveSearchAdInfo,
    ExpandedDynamicSearchAdInfo,
)
from google.ads.googleads.v23.common.types.ad_asset import AdTextAsset

log = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════
# ENUMY — zweryfikowane, przetestowane na żywo
# ═══════════════════════════════════════════════════════════════════

ENABLED = 2
PAUSED = 3
PERFORMANCE_MAX = 10
DELIVERY_STANDARD = 2
LISTING_SOURCE_SHOPPING = 2
SUBDIVISION = 2
UNIT_INCLUDED = 3
UNIT_EXCLUDED = 4
PRODUCT_TYPE_LEVEL1 = 2
PRODUCT_TYPE_LEVEL2 = 3
DOES_NOT_CONTAIN_EU_POLITICAL_ADS = 3
MATCH_BROAD = 4
MATCH_PHRASE = 3
MATCH_EXACT = 2
# TargetImpressionShare.location
TIS_ANYWHERE = 2
TIS_TOP = 3
TIS_ABSOLUTE_TOP = 4


# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════

def _service(ctx):
    return ctx.client._client.get_service("GoogleAdsService")


def _validate_kwargs(func_name: str, kwargs: dict, hints: dict[str, str]) -> None:
    """Runtime validation — łap złe nazwy parametrów z czytelnym komunikatem.

    hints: mapowanie 'zły_param' → 'poprawna podpowiedź'
    """
    if not kwargs:
        return
    for bad_key in kwargs:
        if bad_key in hints:
            raise TypeError(
                f"{func_name}(): nieznany parametr '{bad_key}'. {hints[bad_key]}"
            )
    unknown = ", ".join(f"'{k}'" for k in kwargs)
    raise TypeError(f"{func_name}(): nieznane parametry: {unknown}")


def _cid(ctx) -> str:
    return ctx.account.id.replace("-", "")


def _resolve_campaign(ctx, ref: str) -> dict:
    """Znajdź kampanię po nazwie lub ID. Zwraca dict z id, name, status, resource_name, budget_rn."""
    cid = _cid(ctx)
    safe = ref.replace("'", "\\'")

    if ref.strip().isdigit():
        rows = ctx.client.query(
            f"SELECT campaign.id, campaign.name, campaign.status, campaign.campaign_budget "
            f"FROM campaign WHERE campaign.id = {ref.strip()}"
        )
    else:
        rows = ctx.client.query(
            f"SELECT campaign.id, campaign.name, campaign.status, campaign.campaign_budget "
            f"FROM campaign WHERE campaign.name = '{safe}'"
        )
        if not rows:
            rows = ctx.client.query(
                f"SELECT campaign.id, campaign.name, campaign.status, campaign.campaign_budget "
                f"FROM campaign WHERE campaign.name LIKE '%{safe}%'"
            )

    if not rows:
        raise ValueError(f"Nie znaleziono kampanii: '{ref}'")
    if len(rows) > 1:
        names = [f"  - {r['name']} (ID: {r['id']})" for r in rows[:10]]
        raise ValueError(
            f"Znaleziono {len(rows)} kampanii pasujących do '{ref}':\n"
            + "\n".join(names) + "\nPodaj dokładniejszą nazwę lub ID."
        )

    r = rows[0]
    return {
        "id": str(r["id"]),
        "name": r["name"],
        "status": r["status"],
        "resource_name": f"customers/{cid}/campaigns/{r['id']}",
        "budget_rn": r.get("campaign_budget", ""),
    }


def _detect_merchant_id(ctx) -> int | None:
    rows = ctx.client.query(
        "SELECT campaign.shopping_setting.merchant_id, campaign.id "
        "FROM campaign "
        "WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX' "
        "AND campaign.shopping_setting.merchant_id > 0 LIMIT 1"
    )
    return rows[0].get("merchant_id") if rows else None


def _detect_final_url(ctx) -> str:
    rows = ctx.client.query(
        "SELECT asset_group.final_urls FROM asset_group "
        "WHERE campaign.shopping_setting.merchant_id > 0 LIMIT 1"
    )
    if rows:
        urls = rows[0].get("final_urls")
        # RepeatedScalarContainer nie jest list — sprawdzaj iterable + len
        if urls and len(urls) > 0:
            return str(urls[0])
    # Fallback: dowolny asset group
    rows = ctx.client.query(
        "SELECT asset_group.final_urls FROM asset_group LIMIT 1"
    )
    if rows:
        urls = rows[0].get("final_urls")
        if urls and len(urls) > 0:
            return str(urls[0])
    return "https://example.com/"


def _apply_label(ctx, campaign_ids: list[str]):
    if ctx.account.skip_labels:
        return
    cid = _cid(ctx)
    service = _service(ctx)
    label_name = f"BDOS:{date.today().strftime('%d.%m')}"

    existing = ctx.client.query(
        f"SELECT label.id, label.name FROM label WHERE label.name = '{label_name}'"
    )
    if existing:
        label_rn = f"customers/{cid}/labels/{existing[0]['label_id']}"
    else:
        lbl = Label()
        lbl.name = label_name
        resp = service.mutate(
            customer_id=cid,
            mutate_operations=[MutateOperation(label_operation=LabelOperation(create=lbl))],
        )
        label_rn = resp.mutate_operation_responses[0].label_result.resource_name

    ops = []
    for camp_id in campaign_ids:
        cl = CampaignLabel()
        cl.campaign = f"customers/{cid}/campaigns/{camp_id}"
        cl.label = label_rn
        ops.append(MutateOperation(campaign_label_operation=CampaignLabelOperation(create=cl)))

    if ops:
        try:
            service.mutate(customer_id=cid, mutate_operations=ops)
        except GoogleAdsException as e:
            if "ALREADY_EXISTS" in str(e):
                log.debug("Label already exists on campaign(s)")
            else:
                log.debug("Label error: %s", e)


def _friendly_error(e: Exception) -> str:
    msg = str(e)
    msg = re.sub(r'developer[_-]?token["\s:=]+\S+', '[REDACTED]', msg, flags=re.IGNORECASE)
    msg = re.sub(r'\b\d{3}[-]?\d{3}[-]?\d{4}\b', '***-***-****', msg)
    if "RESOURCE_NOT_FOUND" in msg:
        return "Nie znaleziono zasobu — sprawdź czy kampania/grupa istnieje"
    if "DUPLICATE" in msg:
        return "Element o tej nazwie już istnieje"
    if "QUOTA_ERROR" in msg:
        return "Przekroczono limit API — spróbuj za chwilę"
    if "does not have the same domain" in msg:
        return "URL kampanii nie pasuje do domeny w Merchant Center — sprawdź final_url"
    if "Multiple requests" in msg or "CONCURRENT_MODIFICATION" in msg:
        return "Równoczesna modyfikacja zasobu — spróbuj ponownie za chwilę"
    if "FIELD_HAS_SUBFIELDS" in msg:
        return "Błąd update_mask — wymaga ścieżek do subfields (np. target_spend.target_spend_micros)"
    return msg[:300]


def _build_listing_group_filters(
    cid: str, ag_id: str, ag_rn: str,
    product_types: list[str],
    product_type_level: int = 1,
    parent_product_type: str | None = None,
) -> list:
    """Buduje MutateOperation[] dla listing group filters.

    level=1: root (SUBDIVISION by l1) → l1 types (UNIT_INCLUDED) → everything else (UNIT_EXCLUDED)
    level=2: root (SUBDIVISION by l1) → parent l1 (SUBDIVISION by l2) → l2 types (UNIT_INCLUDED)
             → l2 everything else (UNIT_EXCLUDED) → l1 everything else (UNIT_EXCLUDED)
    """
    def _make_filter(rn, asset_group, type_, parent_rn, dim=None):
        f = AssetGroupListingGroupFilter()
        f.resource_name = rn
        f.asset_group = asset_group
        f.type_ = type_
        f.listing_source = LISTING_SOURCE_SHOPPING
        if parent_rn:
            f.parent_listing_group_filter = parent_rn
        if dim:
            f.case_value = dim
        return f

    def _to_op(f):
        return MutateOperation(
            asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=f)
        )

    tid = -1  # temp ID counter

    def _next_rn():
        nonlocal tid
        rn = f"customers/{cid}/assetGroupListingGroupFilters/{ag_id}~{tid}"
        tid -= 1
        return rn

    # Root — SUBDIVISION by product_type_l1
    root_rn = _next_rn()
    root = _make_filter(root_rn, ag_rn, SUBDIVISION, parent_rn=None)
    ops = [_to_op(root)]

    if product_type_level == 1:
        # L1 types — UNIT_INCLUDED
        for pt in product_types:
            dim = ListingGroupFilterDimension()
            dim.product_type = ListingGroupFilterDimension.ProductType(value=pt, level=PRODUCT_TYPE_LEVEL1)
            ops.append(_to_op(_make_filter(_next_rn(), ag_rn, UNIT_INCLUDED, root_rn, dim)))

        # L1 everything else — UNIT_EXCLUDED
        ee_dim = ListingGroupFilterDimension()
        ee_dim.product_type = ListingGroupFilterDimension.ProductType(level=PRODUCT_TYPE_LEVEL1)
        ops.append(_to_op(_make_filter(_next_rn(), ag_rn, UNIT_EXCLUDED, root_rn, ee_dim)))

    elif product_type_level == 2:
        # Parent L1 — SUBDIVISION (subdivide further by l2)
        parent_dim = ListingGroupFilterDimension()
        parent_dim.product_type = ListingGroupFilterDimension.ProductType(
            value=parent_product_type, level=PRODUCT_TYPE_LEVEL1,
        )
        parent_rn = _next_rn()
        ops.append(_to_op(_make_filter(parent_rn, ag_rn, SUBDIVISION, root_rn, parent_dim)))

        # L2 types — UNIT_INCLUDED
        for pt in product_types:
            dim = ListingGroupFilterDimension()
            dim.product_type = ListingGroupFilterDimension.ProductType(value=pt, level=PRODUCT_TYPE_LEVEL2)
            ops.append(_to_op(_make_filter(_next_rn(), ag_rn, UNIT_INCLUDED, parent_rn, dim)))

        # L2 everything else — UNIT_EXCLUDED
        ee_l2_dim = ListingGroupFilterDimension()
        ee_l2_dim.product_type = ListingGroupFilterDimension.ProductType(level=PRODUCT_TYPE_LEVEL2)
        ops.append(_to_op(_make_filter(_next_rn(), ag_rn, UNIT_EXCLUDED, parent_rn, ee_l2_dim)))

        # L1 everything else — UNIT_EXCLUDED
        ee_l1_dim = ListingGroupFilterDimension()
        ee_l1_dim.product_type = ListingGroupFilterDimension.ProductType(level=PRODUCT_TYPE_LEVEL1)
        ops.append(_to_op(_make_filter(_next_rn(), ag_rn, UNIT_EXCLUDED, root_rn, ee_l1_dim)))

    return ops


# ═══════════════════════════════════════════════════════════════════
# 1. CREATE PMAX FEED-ONLY
# ═══════════════════════════════════════════════════════════════════

def create_pmax_feed_only(
    ctx,
    name: str,
    product_types: list[str],
    budget_daily: float = 10,
    bidding: str = "max_value",
    target_roas: float | None = None,
    merchant_id: int | None = None,
    product_type_level: int = 1,
    parent_product_type: str | None = None,
    dry_run: bool = True,
    **kwargs,
) -> dict:
    """Utwórz kampanię PMax feed-only (bez zasobów).

    Status zawsze PAUSED. Etykieta BDOS:DD.MM automatycznie.
    merchant_id auto-detect z istniejących kampanii jeśli None.

    product_type_level: 1 = filtruj po product_type_l1 (domyślne),
                        2 = filtruj po product_type_l2 (wymaga parent_product_type).
    parent_product_type: wymagany gdy level=2 — wartość product_type_l1 rodzica.
    """
    _validate_kwargs("create_pmax_feed_only", kwargs, {
        "budget": "Użyj: budget_daily=<kwota>",
        "types": "Użyj: product_types=[<lista>]",
        "level": "Użyj: product_type_level=1 lub 2",
        "parent": "Użyj: parent_product_type=<wartość l1>",
        "campaign_name": "Użyj: name=<nazwa>",
    })
    cid = _cid(ctx)

    if not name:
        return {"success": False, "error": "Nazwa kampanii jest wymagana"}
    if not product_types:
        return {"success": False, "error": "Lista product_types jest wymagana"}
    if budget_daily <= 0:
        return {"success": False, "error": "Budżet musi być > 0"}
    if product_type_level not in (1, 2):
        return {"success": False, "error": "product_type_level musi być 1 lub 2"}
    if product_type_level == 2 and not parent_product_type:
        return {"success": False, "error": "parent_product_type wymagany gdy product_type_level=2"}

    if merchant_id is None:
        merchant_id = _detect_merchant_id(ctx)
        if merchant_id is None:
            return {"success": False, "error": "Nie znaleziono merchant_id — podaj ręcznie"}

    if bidding == "target_roas":
        if target_roas is None:
            target_roas = ctx.account.profile.target_roas
        if target_roas is None:
            return {"success": False, "error": "target_roas wymagany dla strategii target_roas"}

    safety = ctx.account.safety
    if safety.require_confirm_above and budget_daily > safety.require_confirm_above:
        return {"success": False, "error": f"Budżet {budget_daily} > limit {safety.require_confirm_above} {ctx.account.currency}"}

    if dry_run:
        preview = {
            "name": name, "budget_daily": budget_daily, "currency": ctx.account.currency,
            "bidding": bidding, "target_roas": target_roas, "merchant_id": merchant_id,
            "product_types": product_types, "product_count": len(product_types),
            "product_type_level": product_type_level,
            "status": "PAUSED",
        }
        if product_type_level == 2:
            preview["parent_product_type"] = parent_product_type
        return {"success": True, "dry_run": True, "preview": preview}

    try:
        # Detect URL
        final_url = _detect_final_url(ctx)

        # Temp resource names
        budget_tmp = f"customers/{cid}/campaignBudgets/-1"
        campaign_tmp = f"customers/{cid}/campaigns/-2"
        ag_tmp = f"customers/{cid}/assetGroups/-3"

        # Budget
        budget = CampaignBudget()
        budget.resource_name = budget_tmp
        budget.name = name
        budget.amount_micros = int(budget_daily * 1_000_000)
        budget.delivery_method = DELIVERY_STANDARD
        budget.explicitly_shared = False

        # Campaign
        campaign = Campaign()
        campaign.resource_name = campaign_tmp
        campaign.name = name
        campaign.campaign_budget = budget_tmp
        campaign.advertising_channel_type = PERFORMANCE_MAX
        campaign.status = PAUSED
        campaign.shopping_setting.merchant_id = merchant_id
        campaign.contains_eu_political_advertising = DOES_NOT_CONTAIN_EU_POLITICAL_ADS

        if bidding == "target_roas":
            mcv = MaximizeConversionValue()
            mcv.target_roas = target_roas
            campaign.maximize_conversion_value = mcv
        else:
            campaign.maximize_conversion_value = MaximizeConversionValue()

        # Asset Group
        ag = AssetGroup()
        ag.resource_name = ag_tmp
        ag.name = name
        ag.campaign = campaign_tmp
        ag.final_urls.append(final_url)
        ag.status = ENABLED

        ops = [
            MutateOperation(campaign_budget_operation=CampaignBudgetOperation(create=budget)),
            MutateOperation(campaign_operation=CampaignOperation(create=campaign)),
            MutateOperation(asset_group_operation=AssetGroupOperation(create=ag)),
        ]

        result = ctx.client.mutate(ops, dry_run=False)
        resp = result["response"]

        campaign_rn = resp.mutate_operation_responses[1].campaign_result.resource_name
        ag_rn = resp.mutate_operation_responses[2].asset_group_result.resource_name
        campaign_id = campaign_rn.split("/")[-1]
        ag_id = ag_rn.split("/")[-1]

    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia kampanii: {_friendly_error(e)}"}
    except Exception as e:
        return {"success": False, "error": f"Nieoczekiwany błąd: {_friendly_error(e)}"}

    # Listing Group Filters — osobny mutate (asset group musi istnieć)
    try:
        filter_ops = _build_listing_group_filters(
            cid, ag_id, ag_rn, product_types, product_type_level, parent_product_type,
        )
        ctx.client.mutate(filter_ops, dry_run=False)

    except GoogleAdsException as e:
        return {"success": False, "error": f"Kampania utworzona (ID: {campaign_id}), ale filtry nie powiodły się: {_friendly_error(e)}"}

    try:
        _apply_label(ctx, [campaign_id])
    except Exception:
        pass

    return {
        "success": True, "dry_run": False,
        "campaign_id": campaign_id, "campaign_name": name,
        "budget_daily": budget_daily, "currency": ctx.account.currency,
        "bidding": bidding, "target_roas": target_roas,
        "merchant_id": merchant_id, "product_count": len(product_types),
        "status": "PAUSED",
    }


# ═══════════════════════════════════════════════════════════════════
# 2. PAUSE CAMPAIGN
# ═══════════════════════════════════════════════════════════════════

def pause_campaign(ctx, campaign: str = None, dry_run: bool = True, **kwargs) -> dict:
    """Wstrzymaj kampanię."""
    _validate_kwargs("pause_campaign", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "name": "Użyj: campaign=<nazwa lub ID>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    if camp["status"] == "paused":
        return {"success": False, "error": f"Kampania '{camp['name']}' jest już wstrzymana"}
    if camp["status"] == "removed":
        return {"success": False, "error": f"Kampania '{camp['name']}' jest usunięta"}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "action": "PAUSE", "old_status": camp["status"],
        }}

    try:
        op = CampaignOperation()
        op.update.resource_name = camp["resource_name"]
        op.update.status = PAUSED
        op.update_mask = FieldMask(paths=["status"])

        ctx.client.mutate([MutateOperation(campaign_operation=op)], dry_run=False)

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "old_status": camp["status"], "new_status": "PAUSED"}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd wstrzymywania: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 3. ENABLE CAMPAIGN
# ═══════════════════════════════════════════════════════════════════

def enable_campaign(ctx, campaign: str = None, dry_run: bool = True, **kwargs) -> dict:
    """Włącz kampanię."""
    _validate_kwargs("enable_campaign", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "name": "Użyj: campaign=<nazwa lub ID>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    if camp["status"] == "enabled":
        return {"success": False, "error": f"Kampania '{camp['name']}' jest już włączona"}
    if camp["status"] == "removed":
        return {"success": False, "error": f"Kampania '{camp['name']}' jest usunięta"}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "action": "ENABLE", "old_status": camp["status"],
        }}

    try:
        op = CampaignOperation()
        op.update.resource_name = camp["resource_name"]
        op.update.status = ENABLED
        op.update_mask = FieldMask(paths=["status"])

        ctx.client.mutate([MutateOperation(campaign_operation=op)], dry_run=False)

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "old_status": camp["status"], "new_status": "ENABLED"}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd włączania: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 4. CHANGE BUDGET
# ═══════════════════════════════════════════════════════════════════

def change_budget(ctx, campaign: str = None, new_daily: float = None, dry_run: bool = True, **kwargs) -> dict:
    """Zmień budżet dzienny kampanii. Ostrzega przy zmianach >30%."""
    _validate_kwargs("change_budget", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "budget": "Użyj: new_daily=<kwota>",
        "budget_daily": "Użyj: new_daily=<kwota>",
        "daily": "Użyj: new_daily=<kwota>",
        "amount": "Użyj: new_daily=<kwota>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if new_daily is None:
        return {"success": False, "error": "Parametr 'new_daily' jest wymagany (kwota PLN/dzień)"}
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    if new_daily <= 0:
        return {"success": False, "error": "Budżet musi być > 0"}

    budget_rn = camp["budget_rn"]
    if not budget_rn:
        return {"success": False, "error": "Nie znaleziono budżetu kampanii"}

    old_rows = ctx.client.query(
        f"SELECT campaign_budget.amount_micros, campaign_budget.resource_name "
        f"FROM campaign_budget WHERE campaign_budget.resource_name = '{budget_rn}'"
    )
    if not old_rows:
        return {"success": False, "error": "Nie znaleziono budżetu"}

    old_daily = old_rows[0].get("budget", 0)
    change_pct = ((new_daily - old_daily) / old_daily * 100) if old_daily > 0 else 0

    safety = ctx.account.safety
    if safety.require_confirm_above and new_daily > safety.require_confirm_above:
        return {"success": False, "error": f"Budżet {new_daily} > limit {safety.require_confirm_above} {ctx.account.currency}"}
    if safety.min_budget and new_daily < safety.min_budget:
        return {"success": False, "error": f"Budżet {new_daily} < minimum {safety.min_budget} {ctx.account.currency}"}

    warnings = []
    if abs(change_pct) > 30:
        warnings.append(f"Zmiana o {change_pct:+.0f}% — Smart Bidding potrzebuje 7-14 dni na dostosowanie")

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "old_daily": old_daily, "new_daily": new_daily,
            "change_pct": round(change_pct, 1), "currency": ctx.account.currency,
            "warnings": warnings,
        }}

    try:
        op = CampaignBudgetOperation()
        op.update.resource_name = budget_rn
        op.update.amount_micros = int(new_daily * 1_000_000)
        op.update_mask = FieldMask(paths=["amount_micros"])

        ctx.client.mutate([MutateOperation(campaign_budget_operation=op)], dry_run=False)

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "old_daily": old_daily, "new_daily": new_daily,
                "change_pct": round(change_pct, 1), "currency": ctx.account.currency,
                "warnings": warnings}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany budżetu: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 5. ADD NEGATIVES
# ═══════════════════════════════════════════════════════════════════

def add_negatives(
    ctx, campaign: str = None, keywords: list[str] = None,
    level: str = "campaign", dry_run: bool = True, **kwargs,
) -> dict:
    """Dodaj wykluczające słowa kluczowe. Match type automatyczny: 1 słowo → broad, 2+ → phrase."""
    _validate_kwargs("add_negatives", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "negatives": "Użyj: keywords=[<lista fraz>]",
        "negative_keywords": "Użyj: keywords=[<lista fraz>]",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if not keywords:
        return {"success": False, "error": "Lista keywords jest pusta"}
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    prepared = []
    for kw in keywords:
        kw = kw.strip()
        if not kw:
            continue
        mt = MATCH_BROAD if len(kw.split()) == 1 else MATCH_PHRASE
        mt_name = "broad" if mt == MATCH_BROAD else "phrase"
        prepared.append({"keyword": kw, "match_type": mt, "match_name": mt_name})

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "level": level, "keywords": prepared, "count": len(prepared),
        }}

    try:
        ops = []
        for item in prepared:
            crit = CampaignCriterion()
            crit.campaign = camp["resource_name"]
            crit.negative = True
            crit.keyword = KeywordInfo(text=item["keyword"], match_type=item["match_type"])
            ops.append(MutateOperation(
                campaign_criterion_operation=CampaignCriterionOperation(create=crit)
            ))

        ctx.client.mutate(ops, dry_run=False)

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "added_count": len(prepared), "keywords": prepared}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd dodawania negatywów: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 6. CREATE RSA
# ═══════════════════════════════════════════════════════════════════

def create_rsa(
    ctx, campaign: str = None, ad_group: str = None,
    headlines: list[str] = None, descriptions: list[str] = None,
    final_url: str = None, path1: str = "", path2: str = "",
    dry_run: bool = True, **kwargs,
) -> dict:
    """Utwórz reklamę RSA. Waliduje znaki (30/90/15) przed wysłaniem."""
    _validate_kwargs("create_rsa", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "ad_group_id": "Użyj: ad_group=<nazwa lub ID>",
        "ad_group_name": "Użyj: ad_group=<nazwa lub ID>",
        "url": "Użyj: final_url=<URL>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany"}
    if ad_group is None:
        return {"success": False, "error": "Parametr 'ad_group' jest wymagany"}
    if not headlines:
        return {"success": False, "error": "Parametr 'headlines' jest wymagany (lista nagłówków)"}
    if not descriptions:
        return {"success": False, "error": "Parametr 'descriptions' jest wymagany (lista opisów)"}
    if not final_url:
        return {"success": False, "error": "Parametr 'final_url' jest wymagany"}
    # Walidacja
    errors = []
    for i, h in enumerate(headlines):
        if len(h) > 30:
            errors.append(f"Nagłówek {i+1} za długi: '{h}' ({len(h)} zn., max 30)")
    for i, d in enumerate(descriptions):
        if len(d) > 90:
            errors.append(f"Opis {i+1} za długi: '{d}' ({len(d)} zn., max 90)")
    if path1 and len(path1) > 15:
        errors.append(f"Path1 za długi: '{path1}' ({len(path1)} zn., max 15)")
    if path2 and len(path2) > 15:
        errors.append(f"Path2 za długi: '{path2}' ({len(path2)} zn., max 15)")
    if len(headlines) < 3:
        errors.append(f"Za mało nagłówków: {len(headlines)} (min 3)")
    if len(headlines) > 15:
        errors.append(f"Za dużo nagłówków: {len(headlines)} (max 15)")
    if len(descriptions) < 2:
        errors.append(f"Za mało opisów: {len(descriptions)} (min 2)")
    if len(descriptions) > 4:
        errors.append(f"Za dużo opisów: {len(descriptions)} (max 4)")
    if errors:
        return {"success": False, "error": "Walidacja reklamy:\n" + "\n".join(f"  • {e}" for e in errors)}

    # Resolve campaign
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    # Resolve ad group
    cid = _cid(ctx)
    safe_ag = ad_group.replace("'", "\\'")
    ag_rows = ctx.client.query(
        f"SELECT ad_group.id, ad_group.name, ad_group.status, ad_group.type "
        f"FROM ad_group "
        f"WHERE campaign.id = {camp['id']} AND ad_group.name = '{safe_ag}'"
    )
    if not ag_rows:
        ag_rows = ctx.client.query(
            f"SELECT ad_group.id, ad_group.name, ad_group.status, ad_group.type "
            f"FROM ad_group "
            f"WHERE campaign.id = {camp['id']} AND ad_group.name LIKE '%{safe_ag}%'"
        )
    if not ag_rows:
        return {"success": False, "error": f"Nie znaleziono grupy reklam '{ad_group}' w kampanii '{camp['name']}'"}
    if len(ag_rows) > 1:
        names = [r.get("ad_group_name", "?") for r in ag_rows[:5]]
        return {"success": False, "error": f"Znaleziono {len(ag_rows)} grup: {names}. Podaj dokładniejszą nazwę."}

    ag_id = str(ag_rows[0]["ad_group_id"])
    ag_name = ag_rows[0].get("ad_group_name", ad_group)
    ag_type = ag_rows[0].get("ad_group_type", "")
    ag_rn = f"customers/{cid}/adGroups/{ag_id}"

    # ad_group.type: 13 = SEARCH_DYNAMIC_ADS — RSA nie działa w grupie DSA
    if str(ag_type) in ("search_dynamic_ads", "13"):
        return {"success": False, "error": f"Grupa '{ag_name}' to DSA — użyj create_dsa() zamiast create_rsa()."}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign": camp["name"], "ad_group": ag_name,
            "headlines": [{"text": h, "chars": len(h)} for h in headlines],
            "descriptions": [{"text": d, "chars": len(d)} for d in descriptions],
            "final_url": final_url, "path1": path1, "path2": path2,
        }}

    try:
        ad = AdGroupAd()
        ad.ad_group = ag_rn
        ad.status = ENABLED

        rsa = ResponsiveSearchAdInfo()
        for h in headlines:
            rsa.headlines.append(AdTextAsset(text=h))
        for d in descriptions:
            rsa.descriptions.append(AdTextAsset(text=d))

        if path1:
            rsa.path1 = path1
        if path2:
            rsa.path2 = path2

        ad.ad.responsive_search_ad = rsa
        ad.ad.final_urls.append(final_url)

        result = ctx.client.mutate(
            [MutateOperation(ad_group_ad_operation=AdGroupAdOperation(create=ad))],
            dry_run=False,
        )

        ad_rn = result["response"].mutate_operation_responses[0].ad_group_ad_result.resource_name
        _apply_label(ctx, [camp["id"]])

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "ad_group_id": ag_id, "ad_group_name": ag_name,
                "ad_resource_name": ad_rn,
                "headline_count": len(headlines), "description_count": len(descriptions)}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia RSA: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 7. CHANGE BIDDING
# ═══════════════════════════════════════════════════════════════════

def change_bidding(
    ctx, campaign: str = None, strategy: str = None,
    target_roas: float | None = None,
    target_cpa: float | None = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Zmień strategię biddingu kampanii.

    Strategie: max_value, target_roas, max_conversions, target_cpa,
    manual_cpc, target_impression_share.
    """
    _validate_kwargs("change_bidding", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "bid_strategy": "Użyj: strategy=<max_value|target_roas|...>",
        "bidding": "Użyj: strategy=<max_value|target_roas|...>",
        "bidding_strategy": "Użyj: strategy=<max_value|target_roas|...>",
        "roas": "Użyj: target_roas=<wartość>",
        "cpa": "Użyj: target_cpa=<wartość>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if strategy is None:
        return {"success": False, "error": "Parametr 'strategy' jest wymagany (max_value|target_roas|max_conversions|target_cpa|manual_cpc|target_impression_share)"}
    VALID = ("max_value", "target_roas", "max_conversions", "target_cpa",
             "manual_cpc", "target_impression_share")
    if strategy not in VALID:
        return {"success": False, "error": f"Nieznana strategia: {strategy}. Dostępne: {VALID}"}

    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    if strategy == "target_roas":
        if target_roas is None:
            target_roas = ctx.account.profile.target_roas
        if target_roas is None:
            return {"success": False, "error": "target_roas wymagany (np. 3.0 = 300%)"}

    if strategy == "target_cpa":
        if target_cpa is None:
            target_cpa = ctx.account.profile.target_cpa
        if target_cpa is None:
            return {"success": False, "error": f"target_cpa wymagany (w {ctx.account.currency})"}

    # Current strategy
    rows = ctx.client.query(
        f"SELECT campaign.bidding_strategy_type, campaign.id "
        f"FROM campaign WHERE campaign.id = {camp['id']}"
    )
    old_strategy = rows[0].get("bidding_strategy_type", "unknown") if rows else "unknown"

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "old_strategy": old_strategy, "new_strategy": strategy,
            "target_roas": target_roas, "target_cpa": target_cpa,
        }}

    try:
        op = CampaignOperation()
        op.update.resource_name = camp["resource_name"]
        mask_paths = []

        if strategy == "max_value":
            mcv = MaximizeConversionValue()
            mcv.target_roas = 0  # Explicit: no target
            op.update.maximize_conversion_value = mcv
            mask_paths.append("maximize_conversion_value.target_roas")

        elif strategy == "target_roas":
            mcv = MaximizeConversionValue()
            mcv.target_roas = target_roas
            op.update.maximize_conversion_value = mcv
            mask_paths.append("maximize_conversion_value.target_roas")

        elif strategy == "max_conversions":
            mc = MaximizeConversions()
            mc.target_cpa_micros = 0  # Explicit: no target
            op.update.maximize_conversions = mc
            mask_paths.append("maximize_conversions.target_cpa_micros")

        elif strategy == "target_cpa":
            mc = MaximizeConversions()
            mc.target_cpa_micros = int(target_cpa * 1_000_000)
            op.update.maximize_conversions = mc
            mask_paths.append("maximize_conversions.target_cpa_micros")

        elif strategy == "manual_cpc":
            op.update.manual_cpc = ManualCpc(enhanced_cpc_enabled=False)
            mask_paths.append("manual_cpc.enhanced_cpc_enabled")

        elif strategy == "target_impression_share":
            tis = TargetImpressionShare()
            tis.location = TIS_ANYWHERE
            tis.location_fraction_micros = 900_000  # 90%
            tis.cpc_bid_ceiling_micros = int(5 * 1_000_000)  # 5 PLN default
            op.update.target_impression_share = tis
            mask_paths.extend([
                "target_impression_share.location",
                "target_impression_share.location_fraction_micros",
                "target_impression_share.cpc_bid_ceiling_micros",
            ])

        op.update_mask = FieldMask(paths=mask_paths)

        ctx.client.mutate([MutateOperation(campaign_operation=op)], dry_run=False)

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "old_strategy": old_strategy, "new_strategy": strategy,
                "target_roas": target_roas, "target_cpa": target_cpa}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany strategii: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 8. CREATE DSA (Dynamic Search Ad)
# ═══════════════════════════════════════════════════════════════════

def create_dsa(
    ctx, campaign: str = None, ad_group: str = None,
    description: str = None, description2: str = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Utwórz reklamę DSA. Nagłówki generuje Google z landing page.

    Wymaga ad group typu SEARCH_DYNAMIC_ADS (type=13).
    Opisy: max 90 znaków każdy.
    """
    _validate_kwargs("create_dsa", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "ad_group_id": "Użyj: ad_group=<nazwa lub ID>",
        "ad_group_name": "Użyj: ad_group=<nazwa lub ID>",
        "descriptions": "DSA ma 2 osobne opisy: description=<tekst>, description2=<tekst>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany"}
    if ad_group is None:
        return {"success": False, "error": "Parametr 'ad_group' jest wymagany"}
    if not description:
        return {"success": False, "error": "Parametr 'description' jest wymagany"}
    if not description2:
        return {"success": False, "error": "Parametr 'description2' jest wymagany"}
    # Walidacja
    errors = []
    if len(description) > 90:
        errors.append(f"Opis 1 za długi: '{description}' ({len(description)} zn., max 90)")
    if len(description2) > 90:
        errors.append(f"Opis 2 za długi: '{description2}' ({len(description2)} zn., max 90)")
    if not description.strip():
        errors.append("Opis 1 jest wymagany")
    if not description2.strip():
        errors.append("Opis 2 jest wymagany")
    if errors:
        return {"success": False, "error": "Walidacja DSA:\n" + "\n".join(f"  • {e}" for e in errors)}

    # Resolve campaign
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    # Resolve ad group — MUSI być typu SEARCH_DYNAMIC_ADS (13)
    cid = _cid(ctx)
    safe_ag = ad_group.replace("'", "\\'")

    if ad_group.strip().isdigit():
        ag_rows = ctx.client.query(
            f"SELECT ad_group.id, ad_group.name, ad_group.type "
            f"FROM ad_group "
            f"WHERE campaign.id = {camp['id']} AND ad_group.id = {ad_group.strip()}"
        )
    else:
        ag_rows = ctx.client.query(
            f"SELECT ad_group.id, ad_group.name, ad_group.type "
            f"FROM ad_group "
            f"WHERE campaign.id = {camp['id']} AND ad_group.name = '{safe_ag}'"
        )
        if not ag_rows:
            ag_rows = ctx.client.query(
                f"SELECT ad_group.id, ad_group.name, ad_group.type "
                f"FROM ad_group "
                f"WHERE campaign.id = {camp['id']} AND ad_group.name LIKE '%{safe_ag}%'"
            )

    if not ag_rows:
        return {"success": False, "error": f"Nie znaleziono grupy reklam '{ad_group}' w kampanii '{camp['name']}'"}
    if len(ag_rows) > 1:
        names = [r.get("ad_group_name", "?") for r in ag_rows[:5]]
        return {"success": False, "error": f"Znaleziono {len(ag_rows)} grup: {names}. Podaj dokładniejszą nazwę."}

    ag = ag_rows[0]
    ag_id = str(ag["ad_group_id"])
    ag_name = ag.get("ad_group_name", ad_group)
    ag_type = ag.get("ad_group_type", "")

    # ad_group.type: 13 = SEARCH_DYNAMIC_ADS (int z API)
    if str(ag_type) not in ("search_dynamic_ads", "13"):
        return {"success": False, "error": f"Grupa '{ag_name}' ma typ '{ag_type}' — DSA wymaga grupy typu SEARCH_DYNAMIC_ADS. Użyj create_rsa() dla zwykłych grup."}

    ag_rn = f"customers/{cid}/adGroups/{ag_id}"

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign": camp["name"], "ad_group": ag_name,
            "description": {"text": description, "chars": len(description)},
            "description2": {"text": description2, "chars": len(description2)},
            "note": "Nagłówki i URL generowane dynamicznie przez Google z landing page",
        }}

    try:
        ad = AdGroupAd()
        ad.ad_group = ag_rn
        ad.status = ENABLED

        dsa = ExpandedDynamicSearchAdInfo()
        dsa.description = description
        dsa.description2 = description2
        ad.ad.expanded_dynamic_search_ad = dsa

        result = ctx.client.mutate(
            [MutateOperation(ad_group_ad_operation=AdGroupAdOperation(create=ad))],
            dry_run=False,
        )

        ad_rn = result["response"].mutate_operation_responses[0].ad_group_ad_result.resource_name
        _apply_label(ctx, [camp["id"]])

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "ad_group_id": ag_id, "ad_group_name": ag_name,
                "ad_resource_name": ad_rn}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia DSA: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 9. MANAGE LISTING GROUPS
# ═══════════════════════════════════════════════════════════════════

def manage_listing_groups(
    ctx,
    campaign: str = None,
    product_types: list[str] = None,
    action: str = "exclude",
    asset_group: str | None = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Zmień status filtrów produktów w PMax (exclude/include product types).

    Zamienia UNIT_INCLUDED ↔ UNIT_EXCLUDED na istniejących listing group filters.
    Operacja atomic: remove old + create new w jednym mutate.
    """
    _validate_kwargs("manage_listing_groups", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "types": "Użyj: product_types=[<lista>]",
        "asset_group_id": "Użyj: asset_group=<nazwa lub ID>",
        "asset_group_name": "Użyj: asset_group=<nazwa lub ID>",
    })
    if not campaign:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if not product_types:
        return {"success": False, "error": "Parametr 'product_types' jest wymagany (lista typów produktów)"}
    if action not in ("exclude", "include"):
        return {"success": False, "error": f"Nieznana akcja: '{action}'. Dostępne: exclude, include"}

    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    cid = _cid(ctx)

    # --- Find asset group(s) ---
    ag_rows = ctx.client.query(
        f"SELECT asset_group.id, asset_group.name "
        f"FROM asset_group WHERE campaign.id = {camp['id']}"
    )
    if not ag_rows:
        return {"success": False, "error": f"Kampania '{camp['name']}' nie ma asset groups"}

    if len(ag_rows) == 1:
        ag = ag_rows[0]
    elif asset_group is not None:
        safe_ag = asset_group.strip()
        if safe_ag.isdigit():
            matched = [r for r in ag_rows if str(r.get("asset_group_id")) == safe_ag]
        else:
            matched = [r for r in ag_rows if r.get("asset_group_name", "").lower() == safe_ag.lower()]
            if not matched:
                matched = [r for r in ag_rows if safe_ag.lower() in r.get("asset_group_name", "").lower()]
        if not matched:
            names = [f"  - {r.get('asset_group_name', '?')} (ID: {r.get('asset_group_id')})" for r in ag_rows]
            return {"success": False, "error": f"Nie znaleziono asset group '{asset_group}'. Dostępne:\n" + "\n".join(names)}
        if len(matched) > 1:
            names = [f"  - {r.get('asset_group_name', '?')} (ID: {r.get('asset_group_id')})" for r in matched]
            return {"success": False, "error": f"Znaleziono {len(matched)} asset groups:\n" + "\n".join(names) + "\nPodaj dokładniejszą nazwę lub ID."}
        ag = matched[0]
    else:
        names = [f"  - {r.get('asset_group_name', '?')} (ID: {r.get('asset_group_id')})" for r in ag_rows]
        return {"success": False, "error": f"Kampania ma {len(ag_rows)} asset groups — podaj parametr asset_group:\n" + "\n".join(names)}

    ag_id = str(ag.get("asset_group_id"))
    ag_name = ag.get("asset_group_name", "?")
    ag_rn = f"customers/{cid}/assetGroups/{ag_id}"

    # --- Read current listing group filters ---
    # Short keys after client.query(): resource_name, asset_group_listing_group_filter_type,
    # value, level, parent_listing_group_filter
    filters_raw = ctx.client.query(
        f"SELECT asset_group_listing_group_filter.resource_name, "
        f"asset_group_listing_group_filter.type, "
        f"asset_group_listing_group_filter.case_value.product_type.value, "
        f"asset_group_listing_group_filter.case_value.product_type.level, "
        f"asset_group_listing_group_filter.parent_listing_group_filter "
        f"FROM asset_group_listing_group_filter "
        f"WHERE asset_group.id = {ag_id}"
    )
    if not filters_raw:
        return {"success": False, "error": f"Asset group '{ag_name}' nie ma listing group filters"}

    target_type = UNIT_EXCLUDED if action == "exclude" else UNIT_INCLUDED
    changes = []
    skipped = []

    for pt in product_types:
        pt_lower = pt.strip().lower()
        matched_filter = None
        for f in filters_raw:
            f_type = f.get("asset_group_listing_group_filter_type")
            if f_type == SUBDIVISION:
                continue
            f_value = str(f.get("value", "") or "").strip()
            if not f_value:
                continue
            if pt_lower in f_value.lower():
                matched_filter = f
                break

        if matched_filter is None:
            available = sorted(set(
                str(f.get("value", "")).strip() for f in filters_raw
                if f.get("asset_group_listing_group_filter_type") != SUBDIVISION
                and str(f.get("value", "")).strip()
            ))
            return {"success": False, "error":
                    f"Nie znaleziono product type '{pt}' w filtrach.\n"
                    f"Dostępne wartości: {', '.join(available[:20])}"}

        cur_type = matched_filter.get("asset_group_listing_group_filter_type")
        if cur_type == target_type:
            skipped.append({
                "product_type": str(matched_filter.get("value", "")),
                "reason": f"już {'EXCLUDED' if action == 'exclude' else 'INCLUDED'}",
            })
        else:
            changes.append({
                "matched_value": str(matched_filter.get("value", "")),
                "old_type": "INCLUDED" if cur_type == UNIT_INCLUDED else "EXCLUDED",
                "new_type": "EXCLUDED" if action == "exclude" else "INCLUDED",
                "resource_name": matched_filter.get("resource_name", ""),
                "parent": matched_filter.get("parent_listing_group_filter", ""),
                "level": matched_filter.get("level"),
            })

    if not changes:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_name": camp["name"], "asset_group": ag_name,
            "action": action, "changes": [], "skipped": skipped,
            "message": "Brak zmian — wszystkie product types już mają żądany status",
        }}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "asset_group": ag_name, "action": action,
            "changes": [{"product_type": c["matched_value"],
                         "old": c["old_type"], "new": c["new_type"]} for c in changes],
            "skipped": skipped,
        }}

    # --- Execute: remove old + create new (atomic mutate) ---
    try:
        ops = []

        # Removes first
        for c in changes:
            ops.append(MutateOperation(
                asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(
                    remove=c["resource_name"]
                )
            ))

        # Then creates with new type
        for i, c in enumerate(changes):
            temp_rn = f"customers/{cid}/assetGroupListingGroupFilters/{ag_id}~{-(i + 1)}"

            dim = ListingGroupFilterDimension()
            dim.product_type = ListingGroupFilterDimension.ProductType(
                value=c["matched_value"], level=c["level"]
            )

            new_filter = AssetGroupListingGroupFilter()
            new_filter.resource_name = temp_rn
            new_filter.asset_group = ag_rn
            new_filter.type_ = target_type
            new_filter.listing_source = LISTING_SOURCE_SHOPPING
            new_filter.parent_listing_group_filter = c["parent"]
            new_filter.case_value = dim
            ops.append(MutateOperation(
                asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(
                    create=new_filter
                )
            ))

        ctx.client.mutate(ops, dry_run=False)

        return {
            "success": True, "dry_run": False,
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "asset_group": ag_name, "action": action,
            "changed_count": len(changes),
            "changes": [{"product_type": c["matched_value"],
                         "old": c["old_type"], "new": c["new_type"]} for c in changes],
            "skipped": skipped,
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany filtrów: {_friendly_error(e)}"}
