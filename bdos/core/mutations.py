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
from google.ads.googleads.v23.services.types.ad_group_service import AdGroupOperation
from google.ads.googleads.v23.services.types.ad_group_ad_service import AdGroupAdOperation
from google.ads.googleads.v23.services.types.ad_group_criterion_service import AdGroupCriterionOperation
from google.ads.googleads.v23.services.types.label_service import LabelOperation
from google.ads.googleads.v23.services.types.campaign_label_service import CampaignLabelOperation
from google.ads.googleads.v23.services.types.asset_service import AssetOperation
from google.ads.googleads.v23.services.types.campaign_asset_service import CampaignAssetOperation
from google.ads.googleads.v23.services.types.customer_negative_criterion_service import CustomerNegativeCriterionOperation
from google.ads.googleads.v23.services.types.bidding_strategy_service import BiddingStrategyOperation

from google.ads.googleads.v23.resources.types.campaign_budget import CampaignBudget
from google.ads.googleads.v23.resources.types.campaign import Campaign
from google.ads.googleads.v23.resources.types.asset_group import AssetGroup
from google.ads.googleads.v23.resources.types.asset_group_listing_group_filter import (
    AssetGroupListingGroupFilter,
    ListingGroupFilterDimension,
)
from google.ads.googleads.v23.resources.types.campaign_criterion import CampaignCriterion
from google.ads.googleads.v23.resources.types.ad_group import AdGroup
from google.ads.googleads.v23.resources.types.ad_group_ad import AdGroupAd
from google.ads.googleads.v23.resources.types.ad_group_criterion import AdGroupCriterion
from google.ads.googleads.v23.resources.types.label import Label
from google.ads.googleads.v23.resources.types.campaign_label import CampaignLabel
from google.ads.googleads.v23.resources.types.asset import Asset
from google.ads.googleads.v23.resources.types.campaign_asset import CampaignAsset
from google.ads.googleads.v23.resources.types.customer_negative_criterion import CustomerNegativeCriterion
from google.ads.googleads.v23.resources.types.bidding_strategy import BiddingStrategy

from google.ads.googleads.v23.common.types.bidding import (
    MaximizeConversionValue,
    MaximizeConversions,
    ManualCpc,
    TargetImpressionShare,
    TargetSpend,
)
from google.ads.googleads.v23.common.types.criteria import KeywordInfo, ListingGroupInfo, WebpageInfo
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
FIELD_TYPE_SITELINK = 13
SEARCH_CHANNEL = 2
SHOPPING_CHANNEL = 4
AD_GROUP_SEARCH_STANDARD = 2
AD_GROUP_SEARCH_DYNAMIC_ADS = 13
AD_GROUP_SHOPPING_PRODUCT = 4
LISTING_GROUP_UNIT = 3
# AssetLinkStatus — inne niż CampaignStatus!
ASSET_LINK_ENABLED = 2
ASSET_LINK_PAUSED = 4
# DayOfWeek — UWAGA: MONDAY=2 (nie 1!), 0=UNSPECIFIED
DAY_MONDAY = 2
DAY_TUESDAY = 3
DAY_WEDNESDAY = 4
DAY_THURSDAY = 5
DAY_FRIDAY = 6
DAY_SATURDAY = 7
DAY_SUNDAY = 8
# MinuteOfHour — UWAGA: ZERO=2 (nie 0!), 0=UNSPECIFIED
MINUTE_ZERO = 2
MINUTE_FIFTEEN = 3
MINUTE_THIRTY = 4
MINUTE_FORTY_FIVE = 5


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


def _resolve_campaign(ctx, ref: str | int) -> dict:
    """Znajdź kampanię po nazwie lub ID. Zwraca dict z id, name, status, resource_name, budget_rn."""
    cid = _cid(ctx)
    ref = str(ref)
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
    # Fallback: domena sklepu z Merchant Center feed
    rows = ctx.client.query(
        "SELECT shopping_product.item.landing_page_url FROM shopping_product LIMIT 1"
    )
    if rows:
        url = rows[0].get("landing_page_url", "")
        if url:
            from urllib.parse import urlparse
            p = urlparse(url)
            return f"{p.scheme}://{p.netloc}/"
    return "https://example.com/"


def _detect_geo_targets(ctx) -> list[str]:
    """Wykryj geo targets z istniejących kampanii na koncie.

    Zwraca listę geo_target_constant resource names (np. 'geoTargetConstants/2616').
    Fallback: Polska (2616) jeśli brak kampanii z geo.
    """
    cid = _cid(ctx)
    rows = ctx.client.query(
        "SELECT campaign_criterion.location.geo_target_constant, campaign.id "
        "FROM campaign_criterion "
        "WHERE campaign_criterion.type = 'LOCATION' "
        "AND campaign.status = 'ENABLED' "
        "LIMIT 50",
        cid,
    )
    geo_constants = set()
    for r in rows:
        gtc = r.get("geo_target_constant", "")
        if gtc:
            geo_constants.add(str(gtc))
    if geo_constants:
        return sorted(geo_constants)
    # Fallback: Polska
    return ["geoTargetConstants/2616"]


def _build_geo_operations(campaign_rn: str, geo_targets: list[str]) -> list:
    """Zbuduj operacje dodania geo targeting do kampanii."""
    ops = []
    for geo in geo_targets:
        criterion = CampaignCriterion()
        criterion.campaign = campaign_rn
        criterion.location.geo_target_constant = geo
        ops.append(MutateOperation(
            campaign_criterion_operation=CampaignCriterionOperation(create=criterion)
        ))
    return ops


def _verify_campaign_geo(ctx, campaign_id: str) -> dict | None:
    """Sprawdź czy kampania ma geo targeting. Zwraca warning dict jeśli brak."""
    cid = _cid(ctx)
    rows = ctx.client.query(
        "SELECT campaign_criterion.location.geo_target_constant, campaign.id "
        "FROM campaign_criterion "
        f"WHERE campaign.id = {campaign_id} "
        "AND campaign_criterion.type = 'LOCATION' "
        "LIMIT 1",
        cid,
    )
    if not rows:
        return {
            "warning": f"UWAGA: Kampania {campaign_id} nie ma targetowania geograficznego! "
            "Bez geo kampania może targetować cały świat. Dodaj lokalizację."
        }
    return None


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


def _legacy_to_listing_filters(product_types, product_type_level, parent_product_type):
    """Konwertuje legacy product_types parametry → listing_filters format."""
    if product_type_level == 2 and parent_product_type:
        return [
            {"dimension": "product_type_l1", "values": [parent_product_type]},
            {"dimension": "product_type_l2", "values": product_types},
        ]
    return [{"dimension": "product_type_l1", "values": product_types}]


# Mapowanie nazw wymiarów → (proto attr, proto class/factory, enum/level)
_PRODUCT_TYPE_LEVELS = {
    "product_type_l1": PRODUCT_TYPE_LEVEL1,
    "product_type_l2": PRODUCT_TYPE_LEVEL2,
    "product_type_l3": 4,  # PRODUCT_TYPE_L3
    "product_type_l4": 5,  # PRODUCT_TYPE_L4
    "product_type_l5": 6,  # PRODUCT_TYPE_L5
}

_CUSTOM_LABEL_INDICES = {
    "custom_label_0": 2,  # CUSTOM_ATTRIBUTE_0
    "custom_label_1": 3,
    "custom_label_2": 4,
    "custom_label_3": 5,
    "custom_label_4": 6,
}


def _make_dimension(dimension_name: str, value: str | None = None):
    """Tworzy ListingGroupFilterDimension dla dowolnego wymiaru.

    value=None → everything else (brak wartości, tylko level/index).
    """
    dim = ListingGroupFilterDimension()

    if dimension_name in _PRODUCT_TYPE_LEVELS:
        level = _PRODUCT_TYPE_LEVELS[dimension_name]
        if value is not None:
            dim.product_type = ListingGroupFilterDimension.ProductType(value=value, level=level)
        else:
            dim.product_type = ListingGroupFilterDimension.ProductType(level=level)

    elif dimension_name == "brand":
        if value is not None:
            dim.product_brand = ListingGroupFilterDimension.ProductBrand(value=value)
        else:
            # "everything else" — empty string wystarczy do serializacji oneof
            dim.product_brand = ListingGroupFilterDimension.ProductBrand(value="")

    elif dimension_name in _CUSTOM_LABEL_INDICES:
        index = _CUSTOM_LABEL_INDICES[dimension_name]
        if value is not None:
            dim.product_custom_attribute = ListingGroupFilterDimension.ProductCustomAttribute(
                value=value, index=index,
            )
        else:
            dim.product_custom_attribute = ListingGroupFilterDimension.ProductCustomAttribute(
                value="", index=index,
            )

    elif dimension_name == "item_id":
        if value is not None:
            dim.product_item_id = ListingGroupFilterDimension.ProductItemId(value=value)
        else:
            dim.product_item_id = ListingGroupFilterDimension.ProductItemId(value="")

    elif dimension_name == "product_channel":
        if value is not None:
            channel_val = 2 if value.upper() == "ONLINE" else 3  # ONLINE=2, LOCAL=3
            dim.product_channel = ListingGroupFilterDimension.ProductChannel(channel=channel_val)
        else:
            dim.product_channel = ListingGroupFilterDimension.ProductChannel()

    elif dimension_name == "product_condition":
        if value is not None:
            cond_map = {"new": 2, "refurbished": 3, "used": 4}
            dim.product_condition = ListingGroupFilterDimension.ProductCondition(
                condition=cond_map.get(value.lower(), 2),
            )
        else:
            dim.product_condition = ListingGroupFilterDimension.ProductCondition()

    else:
        raise ValueError(f"Nieznany wymiar: {dimension_name}. "
                         f"Dostępne: brand, product_type_l1..l5, custom_label_0..4, product_channel, product_condition")

    return dim


_VALID_DIMENSIONS = set(_PRODUCT_TYPE_LEVELS) | set(_CUSTOM_LABEL_INDICES) | {
    "brand", "item_id", "product_channel", "product_condition",
}


def _validate_listing_filters(listing_filters: list[dict]) -> str | None:
    """Waliduje listing_filters. Zwraca error message lub None."""
    if not listing_filters:
        return "listing_filters nie może być puste"
    for i, lf in enumerate(listing_filters):
        if "dimension" not in lf:
            return f"listing_filters[{i}]: brak klucza 'dimension'"
        if lf["dimension"] not in _VALID_DIMENSIONS:
            return f"listing_filters[{i}]: nieznany wymiar '{lf['dimension']}'. Dostępne: {sorted(_VALID_DIMENSIONS)}"
        if "values" not in lf or not lf["values"]:
            return f"listing_filters[{i}]: brak lub pusty klucz 'values'"
    return None


def _build_listing_group_filters(
    cid: str, ag_id: str, ag_rn: str,
    listing_filters: list[dict],
) -> list:
    """Buduje MutateOperation[] dla listing group filters.

    Generic builder — obsługuje dowolną kombinację wymiarów i zagnieżdżeń.

    listing_filters to lista poziomów od root w dół:
    - Jeden element: root → SUBDIVISION → values INCLUDED + everything else EXCLUDED
    - Wiele elementów: każdy pośredni = SUBDIVISION, ostatni = INCLUDED
    """
    def _make_filter(rn, asset_group, type_, parent_rn, dim=None):
        f = AssetGroupListingGroupFilter()
        f.resource_name = rn
        f.asset_group = asset_group
        f.type_ = type_
        f.listing_source = LISTING_SOURCE_SHOPPING
        if parent_rn:
            f.parent_listing_group_filter = parent_rn
        if dim is not None:
            f.case_value = dim
        return f

    def _to_op(f):
        return MutateOperation(
            asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=f)
        )

    tid = -1

    def _next_rn():
        nonlocal tid
        rn = f"customers/{cid}/assetGroupListingGroupFilters/{ag_id}~{tid}"
        tid -= 1
        return rn

    # Root — SUBDIVISION by first dimension
    root_rn = _next_rn()
    root = _make_filter(root_rn, ag_rn, SUBDIVISION, parent_rn=None)
    ops = [_to_op(root)]

    current_parent_rn = root_rn

    for level_idx, level in enumerate(listing_filters):
        dim_name = level["dimension"]
        values = level["values"]
        is_last = (level_idx == len(listing_filters) - 1)

        level_parent_rn = current_parent_rn

        for val in values:
            dim = _make_dimension(dim_name, val)

            if is_last:
                ops.append(_to_op(_make_filter(_next_rn(), ag_rn, UNIT_INCLUDED, level_parent_rn, dim)))
            else:
                sub_rn = _next_rn()
                ops.append(_to_op(_make_filter(sub_rn, ag_rn, SUBDIVISION, level_parent_rn, dim)))
                current_parent_rn = sub_rn

        ee_dim = _make_dimension(dim_name, value=None)
        ops.append(_to_op(_make_filter(_next_rn(), ag_rn, UNIT_EXCLUDED, level_parent_rn, ee_dim)))

    return ops


# ═══════════════════════════════════════════════════════════════════
# 1. CREATE PMAX FEED-ONLY
# ═══════════════════════════════════════════════════════════════════

def create_pmax_feed_only(
    ctx,
    name: str,
    product_types: list[str] | None = None,
    budget_daily: float = 10,
    bidding: str = "max_value",
    target_roas: float | None = None,
    merchant_id: int | None = None,
    product_type_level: int = 1,
    parent_product_type: str | None = None,
    listing_filters: list[dict] | None = None,
    dry_run: bool = True,
    **kwargs,
) -> dict:
    """Utwórz kampanię PMax feed-only (bez zasobów).

    Status zawsze PAUSED. Etykieta BDOS:DD.MM automatycznie.
    merchant_id auto-detect z istniejących kampanii jeśli None.
    target_roas jako mnożnik (np. 5.0 = 500%, 9.0 = 900%). Wartość idzie wprost do API.

    Filtrowanie produktów — dwa sposoby (wymagany jeden):

    1) Legacy (product_types):
       product_types=["panele podłogowe"], product_type_level=1
       product_types=["panele winylowe"], product_type_level=2, parent_product_type="panele podłogowe"

    2) Generic (listing_filters) — obsługuje dowolną kombinację wymiarów:
       listing_filters=[{"dimension": "brand", "values": ["marka X"]}]
       listing_filters=[
           {"dimension": "product_type_l1", "values": ["panele podłogowe"]},
           {"dimension": "product_type_l2", "values": ["panele winylowe"]},
       ]
       listing_filters=[{"dimension": "custom_label_0", "values": ["promo"]}]

       Wymiary: brand, product_type_l1..l5, custom_label_0..4, product_channel, product_condition.
       Wiele elementów w liście = zagnieżdżone subdivision (rodzic → dziecko).
    """
    _validate_kwargs("create_pmax_feed_only", kwargs, {
        "budget": "Użyj: budget_daily=<kwota>",
        "types": "Użyj: product_types=[<lista>]",
        "level": "Użyj: product_type_level=1 lub 2",
        "parent": "Użyj: parent_product_type=<wartość l1>",
        "campaign_name": "Użyj: name=<nazwa>",
    })
    cid = _cid(ctx)

    # Konwersja legacy product_types → listing_filters
    if listing_filters is None and product_types:
        listing_filters = _legacy_to_listing_filters(product_types, product_type_level, parent_product_type)

    if not name:
        return {"success": False, "error": "Nazwa kampanii jest wymagana"}
    if not listing_filters:
        return {"success": False, "error": "Podaj listing_filters lub product_types"}
    if budget_daily <= 0:
        return {"success": False, "error": "Budżet musi być > 0"}

    # Walidacja listing_filters
    lf_error = _validate_listing_filters(listing_filters)
    if lf_error:
        return {"success": False, "error": lf_error}

    if merchant_id is None:
        merchant_id = _detect_merchant_id(ctx)
        if merchant_id is None:
            return {"success": False, "error": "Nie znaleziono merchant_id — podaj ręcznie"}

    if bidding == "target_roas":
        if target_roas is None:
            target_roas = ctx.account.profile.target_roas
        if target_roas is None:
            return {"success": False, "error": "target_roas wymagany jako mnożnik (np. 5.0 = 500%, 9.0 = 900%)"}
        if target_roas < 1.0:
            return {"success": False, "error": f"target_roas={target_roas} to {target_roas*100:.0f}% ROAS. Czy na pewno? Może chodziło o {target_roas*100:.0f}0% (target_roas={target_roas*10:.1f})? Przypomnienie: 5.0 = 500%, 9.0 = 900%."}
        if target_roas > 50:
            return {"success": False, "error": f"target_roas={target_roas} to {target_roas*100:.0f}% — podejrzanie wysoki. Czy podałeś procent zamiast mnożnika? Podaj mnożnik: 5.0 = 500%, 9.0 = 900%."}

    safety = ctx.account.safety
    if safety.require_confirm_above and budget_daily > safety.require_confirm_above:
        return {"success": False, "error": f"Budżet {budget_daily} > limit {safety.require_confirm_above} {ctx.account.currency}"}

    # Pre-detect geo dla preview i tworzenia
    geo_targets = _detect_geo_targets(ctx)

    if dry_run:
        preview = {
            "name": name, "budget_daily": budget_daily, "currency": ctx.account.currency,
            "bidding": bidding, "target_roas": target_roas, "merchant_id": merchant_id,
            "listing_filters": listing_filters,
            "status": "PAUSED",
            "geo_targets": geo_targets,
        }
        return {"success": True, "dry_run": True, "preview": preview}

    try:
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
            mcv.target_roas = target_roas  # mnożnik: 5.0 = 500%
            campaign.maximize_conversion_value = mcv
        else:
            campaign.maximize_conversion_value = MaximizeConversionValue()

        # Asset Group
        ag = AssetGroup()
        ag.resource_name = ag_tmp
        ag.name = name
        ag.campaign = campaign_tmp
        ag.status = ENABLED

        # Geo targeting — użyj geo_targets wykrytych wcześniej (przed dry_run)
        geo_ops = _build_geo_operations(campaign_tmp, geo_targets)

        ops = [
            MutateOperation(campaign_budget_operation=CampaignBudgetOperation(create=budget)),
            MutateOperation(campaign_operation=CampaignOperation(create=campaign)),
            MutateOperation(asset_group_operation=AssetGroupOperation(create=ag)),
        ] + geo_ops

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
            cid, ag_id, ag_rn, listing_filters,
        )
        ctx.client.mutate(filter_ops, dry_run=False)

    except (GoogleAdsException, Exception) as e:
        # Kampania istnieje bez filtrów — wstrzymaj ją żeby nie targetowała wszystkich produktów
        try:
            op = CampaignOperation()
            op.update.resource_name = campaign_rn
            op.update.status = PAUSED
            op.update_mask = FieldMask(paths=["status"])
            ctx.client.mutate([MutateOperation(campaign_operation=op)], dry_run=False)
        except Exception:
            pass  # Kampania i tak jest PAUSED z create, ale gdyby ktoś zmienił default...

        return {
            "success": False,
            "error": (
                f"Kampania utworzona (ID: {campaign_id}) ale filtry produktów nie powiodły się. "
                f"Kampania została WSTRZYMANA żeby nie targetowała wszystkich produktów. "
                f"Napraw filtry i spróbuj ponownie przez manage_listing_groups(). "
                f"Szczegóły: {_friendly_error(e)}"
            ),
            "campaign_id": campaign_id,
            "campaign_name": name,
            "rollback_status": "PAUSED",
        }

    try:
        _apply_label(ctx, [campaign_id])
    except (GoogleAdsException, RuntimeError):
        pass  # Labeling nie blokuje tworzenia kampanii

    result = {
        "success": True, "dry_run": False,
        "campaign_id": campaign_id, "campaign_name": name,
        "budget_daily": budget_daily, "currency": ctx.account.currency,
        "bidding": bidding, "target_roas": target_roas,
        "merchant_id": merchant_id, "listing_filters": listing_filters,
        "status": "PAUSED",
    }

    # Post-create: weryfikacja geo
    geo_warning = _verify_campaign_geo(ctx, campaign_id)
    if geo_warning:
        result["geo_warning"] = geo_warning["warning"]

    return result


# ═══════════════════════════════════════════════════════════════════
# 1b. CREATE SEARCH CAMPAIGN
# ═══════════════════════════════════════════════════════════════════

def create_search_campaign(
    ctx,
    name: str,
    budget_daily: float,
    ad_group_name: str = None,
    keywords: list[str] = None,
    match_types: list[str] = None,
    headlines: list[str] = None,
    descriptions: list[str] = None,
    final_url: str = None,
    path1: str = "",
    path2: str = "",
    bidding: str = "manual_cpc",
    target_search_network: bool = False,
    status: str = "enabled",
    dry_run: bool = True,
    **kwargs,
) -> dict:
    """Utwórz kampanię Search z ad group, keywords i RSA w jednym batchu.

    Tworzy: budżet + kampanię + geo + ad group + keywords + RSA.

    Args:
        ctx: BdosContext
        name: nazwa kampanii
        budget_daily: budżet dzienny w walucie konta
        ad_group_name: nazwa grupy reklam (domyślnie = name)
        keywords: lista fraz kluczowych (bez nawiasów/cudzysłowów)
        match_types: typy dopasowania per keyword ("exact", "phrase", "broad")
            Domyślnie: każda fraza w exact + phrase.
            Jeśli podane — musi mieć tę samą długość co keywords.
        headlines: lista nagłówków RSA (3-15, max 30 znaków każdy)
        descriptions: lista opisów RSA (2-4, max 90 znaków każdy)
        final_url: URL docelowy reklamy
        path1, path2: ścieżki wyświetlane (max 15 znaków)
        bidding: "manual_cpc" (domyślnie) lub "maximize_conversions"
        target_search_network: targetuj partnerów wyszukiwania (domyślnie False)
        status: "enabled" lub "paused" (domyślnie enabled)
        dry_run: True = podgląd, False = wykonaj
    """
    _validate_kwargs("create_search_campaign", kwargs, {
        "campaign_id": "Tworzysz nową kampanię — nie podawaj ID",
        "budget": "Użyj: budget_daily=<kwota>",
        "kw": "Użyj: keywords=[<lista fraz>]",
    })
    cid = _cid(ctx)

    # ── Walidacja ──
    if not name or not name.strip():
        return {"success": False, "error": "Nazwa kampanii jest wymagana"}
    if budget_daily <= 0:
        return {"success": False, "error": "Budżet musi być > 0"}
    if not keywords:
        return {"success": False, "error": "Lista keywords jest wymagana"}
    if not headlines:
        return {"success": False, "error": "Lista headlines jest wymagana (3-15)"}
    if not descriptions:
        return {"success": False, "error": "Lista descriptions jest wymagana (2-4)"}
    if not final_url:
        return {"success": False, "error": "final_url jest wymagany"}

    # Walidacja RSA
    errors = []
    if len(headlines) < 3:
        errors.append(f"Za mało nagłówków: {len(headlines)} (min 3)")
    if len(headlines) > 15:
        errors.append(f"Za dużo nagłówków: {len(headlines)} (max 15)")
    for i, h in enumerate(headlines):
        if len(h) > 30:
            errors.append(f"Nagłówek {i+1} za długi: '{h}' ({len(h)} zn., max 30)")
    if len(descriptions) < 2:
        errors.append(f"Za mało opisów: {len(descriptions)} (min 2)")
    if len(descriptions) > 4:
        errors.append(f"Za dużo opisów: {len(descriptions)} (max 4)")
    for i, d in enumerate(descriptions):
        if len(d) > 90:
            errors.append(f"Opis {i+1} za długi: '{d}' ({len(d)} zn., max 90)")
    if path1 and len(path1) > 15:
        errors.append(f"Path1 za długi: '{path1}' ({len(path1)} zn., max 15)")
    if path2 and len(path2) > 15:
        errors.append(f"Path2 za długi: '{path2}' ({len(path2)} zn., max 15)")
    if errors:
        return {"success": False, "error": "Walidacja reklamy:\n" + "\n".join(f"  • {e}" for e in errors)}

    # match_types: domyślnie exact + phrase per keyword
    if match_types:
        if len(match_types) != len(keywords):
            return {"success": False, "error": f"match_types ({len(match_types)}) musi mieć tę samą długość co keywords ({len(keywords)})"}
        kw_pairs = list(zip(keywords, match_types))
    else:
        kw_pairs = []
        for kw in keywords:
            kw_pairs.append((kw, "exact"))
            kw_pairs.append((kw, "phrase"))

    MATCH_MAP = {"exact": MATCH_EXACT, "phrase": MATCH_PHRASE, "broad": MATCH_BROAD}

    # Safety
    safety = ctx.account.safety
    if safety.require_confirm_above and budget_daily > safety.require_confirm_above:
        return {"success": False, "error": f"Budżet {budget_daily} > limit {safety.require_confirm_above} {ctx.account.currency}"}

    # Geo
    geo_targets = _detect_geo_targets(ctx)
    ad_group_name = ad_group_name or name
    campaign_status = ENABLED if status == "enabled" else PAUSED

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "campaign_name": name, "budget_daily": budget_daily,
            "currency": ctx.account.currency, "bidding": bidding,
            "ad_group_name": ad_group_name,
            "keywords": [f"[{kw}]" if mt == "exact" else f'"{kw}"' if mt == "phrase" else kw for kw, mt in kw_pairs],
            "headlines": headlines, "descriptions": descriptions,
            "final_url": final_url, "path1": path1, "path2": path2,
            "geo_targets": geo_targets, "status": status.upper(),
        }

    try:
        # Temp resource names
        budget_tmp = f"customers/{cid}/campaignBudgets/-1"
        campaign_tmp = f"customers/{cid}/campaigns/-2"
        ag_tmp = f"customers/{cid}/adGroups/-3"

        # 1. Budget
        budget = CampaignBudget()
        budget.resource_name = budget_tmp
        budget.name = f"Budget: {name}"
        budget.amount_micros = int(budget_daily * 1_000_000)
        budget.delivery_method = DELIVERY_STANDARD
        budget.explicitly_shared = False

        # 2. Campaign
        camp = Campaign()
        camp.resource_name = campaign_tmp
        camp.name = name.strip()
        camp.advertising_channel_type = SEARCH_CHANNEL
        camp.status = campaign_status
        camp.campaign_budget = budget_tmp
        camp.network_settings.target_google_search = True
        camp.network_settings.target_search_network = target_search_network
        camp.network_settings.target_content_network = False
        camp.contains_eu_political_advertising = DOES_NOT_CONTAIN_EU_POLITICAL_ADS

        if bidding == "maximize_conversions":
            camp.maximize_conversions = MaximizeConversions()
        else:
            camp.manual_cpc = ManualCpc()

        # 3. Ad Group
        ag = AdGroup()
        ag.resource_name = ag_tmp
        ag.name = ad_group_name
        ag.campaign = campaign_tmp
        ag.type_ = AD_GROUP_SEARCH_STANDARD
        ag.status = ENABLED
        ag.cpc_bid_micros = 2_000_000  # 2 PLN default max CPC

        # 4. Geo
        geo_ops = _build_geo_operations(campaign_tmp, geo_targets)

        # 5. Keywords
        kw_ops = []
        for kw_text, match_type_str in kw_pairs:
            kw_crit = AdGroupCriterion()
            kw_crit.ad_group = ag_tmp
            kw_crit.status = ENABLED
            kw_crit.keyword.text = kw_text
            kw_crit.keyword.match_type = MATCH_MAP[match_type_str]
            kw_ops.append(MutateOperation(
                ad_group_criterion_operation=AdGroupCriterionOperation(create=kw_crit)
            ))

        # 6. RSA
        ad = AdGroupAd()
        ad.ad_group = ag_tmp
        ad.status = ENABLED
        rsa = ad.ad.responsive_search_ad
        for h in headlines:
            ht = AdTextAsset()
            ht.text = h
            rsa.headlines.append(ht)
        for d in descriptions:
            dt = AdTextAsset()
            dt.text = d
            rsa.descriptions.append(dt)
        if path1:
            rsa.path1 = path1
        if path2:
            rsa.path2 = path2
        ad.ad.final_urls.append(final_url)

        ops = [
            MutateOperation(campaign_budget_operation=CampaignBudgetOperation(create=budget)),
            MutateOperation(campaign_operation=CampaignOperation(create=camp)),
            MutateOperation(ad_group_operation=AdGroupOperation(create=ag)),
        ] + geo_ops + kw_ops + [
            MutateOperation(ad_group_ad_operation=AdGroupAdOperation(create=ad)),
        ]

        result = ctx.client.mutate(ops, dry_run=False)
        resp = result["response"]

        campaign_rn = resp.mutate_operation_responses[1].campaign_result.resource_name
        campaign_id = campaign_rn.split("/")[-1]

    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia kampanii: {_friendly_error(e)}"}
    except Exception as e:
        return {"success": False, "error": f"Nieoczekiwany błąd: {_friendly_error(e)}"}

    try:
        _apply_label(ctx, [campaign_id])
    except (GoogleAdsException, RuntimeError):
        pass

    result = {
        "success": True, "dry_run": False,
        "campaign_id": campaign_id, "campaign_name": name,
        "budget_daily": budget_daily, "currency": ctx.account.currency,
        "bidding": bidding, "ad_group_name": ad_group_name,
        "keywords_count": len(kw_pairs),
        "headlines_count": len(headlines),
        "descriptions_count": len(descriptions),
        "geo_targets": geo_targets,
        "status": status.upper(),
    }

    # Post-create: weryfikacja geo
    geo_warning = _verify_campaign_geo(ctx, campaign_id)
    if geo_warning:
        result["geo_warning"] = geo_warning["warning"]

    return result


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
    match_type: str = None, level: str = "campaign",
    dry_run: bool = True, **kwargs,
) -> dict:
    """Dodaj wykluczające słowa kluczowe.

    match_type: "exact", "phrase", "broad" — WYMAGANY. Użytkownik decyduje o match type.
    Działa identycznie na Search, Shopping i PMax.
    """
    _validate_kwargs("add_negatives", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "negatives": "Użyj: keywords=[<lista fraz>]",
        "negative_keywords": "Użyj: keywords=[<lista fraz>]",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if not keywords:
        return {"success": False, "error": "Lista keywords jest pusta"}
    if not match_type:
        return {"success": False, "error": "Parametr 'match_type' jest wymagany: exact, phrase, broad"}
    if match_type.lower() not in ("exact", "phrase", "broad"):
        return {"success": False, "error": f"Nieznany match_type: '{match_type}'. Użyj: exact, phrase, broad"}
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    MT_MAP = {"exact": MATCH_EXACT, "phrase": MATCH_PHRASE, "broad": MATCH_BROAD}
    mt = MT_MAP[match_type.lower()]
    mt_name = match_type.lower()

    prepared = []
    for kw in keywords:
        kw = kw.strip()
        if not kw:
            continue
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
# 5a2. REMOVE NEGATIVES
# ═══════════════════════════════════════════════════════════════════

def remove_negatives(
    ctx, campaign: str = None, keywords: list[str] = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Usuń wykluczające słowa kluczowe z kampanii.

    keywords: lista fraz do usunięcia. Usuwa WSZYSTKIE match type danej frazy.
    Działa identycznie na Search, Shopping i PMax.
    """
    _validate_kwargs("remove_negatives", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if not keywords:
        return {"success": False, "error": "Lista keywords jest pusta"}
    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    # Znajdź istniejące negatywy pasujące do listy
    keywords_lower = [kw.strip().lower() for kw in keywords if kw.strip()]
    gaql = (
        "SELECT campaign_criterion.resource_name, "
        "campaign_criterion.keyword.text, "
        "campaign_criterion.keyword.match_type "
        "FROM campaign_criterion "
        f"WHERE campaign.id = '{camp['id']}' "
        "AND campaign_criterion.negative = TRUE "
        "AND campaign_criterion.type = 'KEYWORD'"
    )
    rows = ctx.client.query(gaql)

    to_remove = []
    for r in rows:
        text = (r.get("text", "") or "").lower()
        if text in keywords_lower:
            mt_raw = r.get("match_type", "?")
            to_remove.append({
                "keyword": r.get("text", ""),
                "match_type": str(mt_raw),
                "resource_name": r.get("resource_name"),
            })

    if not to_remove:
        return {"success": False, "error": f"Nie znaleziono negatywów: {', '.join(keywords_lower)}"}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "keywords": [{"keyword": r["keyword"], "match_type": r["match_type"]} for r in to_remove],
            "count": len(to_remove),
        }}

    try:
        ops = []
        for item in to_remove:
            ops.append(MutateOperation(
                campaign_criterion_operation=CampaignCriterionOperation(
                    remove=item["resource_name"]
                )
            ))

        ctx.client.mutate(ops, dry_run=False, allow_remove=True)

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "removed_count": len(to_remove),
                "keywords": [{"keyword": r["keyword"], "match_type": r["match_type"]} for r in to_remove]}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd usuwania negatywów: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 5b. ADD KEYWORDS (positive)
# ═══════════════════════════════════════════════════════════════════

def add_keywords(
    ctx, campaign: str = None, ad_group: str = None,
    keywords: list = None, dry_run: bool = True, **kwargs,
) -> dict:
    """Dodaj słowa kluczowe do grupy reklam.

    keywords: lista dict {"text": "fraza", "match_type": "exact"|"phrase"|"broad"}
              lub lista stringów (auto: 1 słowo → broad, 2+ → phrase).
    """
    _validate_kwargs("add_keywords", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "ad_group_name": "Użyj: ad_group=<nazwa lub ID>",
        "ad_group_id": "Użyj: ad_group=<nazwa lub ID>",
        "match_type": "Podaj match_type w liście keywords: [{'text': 'fraza', 'match_type': 'exact'}]",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if ad_group is None:
        return {"success": False, "error": "Parametr 'ad_group' jest wymagany (nazwa lub ID)"}
    if not keywords:
        return {"success": False, "error": "Lista keywords jest pusta"}

    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    cid = _cid(ctx)
    camp_id = camp["id"]

    # Resolve ad group
    ag_ref = str(ad_group).strip()
    if ag_ref.isdigit():
        ag_rows = ctx.client.query(
            f"SELECT ad_group.id, ad_group.name FROM ad_group "
            f"WHERE campaign.id = {camp_id} AND ad_group.id = {ag_ref}"
        )
    else:
        safe_ag = ag_ref.replace("'", "\\'")
        ag_rows = ctx.client.query(
            f"SELECT ad_group.id, ad_group.name FROM ad_group "
            f"WHERE campaign.id = {camp_id} AND ad_group.name = '{safe_ag}'"
        )
    if not ag_rows:
        return {"success": False, "error": f"Nie znaleziono grupy reklam '{ad_group}' w kampanii '{camp['name']}'"}
    ag_id = ag_rows[0]["ad_group_id"]
    ag_name = ag_rows[0]["ad_group_name"]

    match_map = {"exact": MATCH_EXACT, "phrase": MATCH_PHRASE, "broad": MATCH_BROAD}

    prepared = []
    for kw in keywords:
        if isinstance(kw, str):
            kw = kw.strip()
            if not kw:
                continue
            mt = MATCH_BROAD if len(kw.split()) == 1 else MATCH_PHRASE
            mt_name = "broad" if mt == MATCH_BROAD else "phrase"
            prepared.append({"text": kw, "match_type": mt, "match_name": mt_name})
        elif isinstance(kw, dict):
            text = kw.get("text", "").strip()
            if not text:
                continue
            mt_str = kw.get("match_type", "phrase").lower()
            mt = match_map.get(mt_str, MATCH_PHRASE)
            prepared.append({"text": text, "match_type": mt, "match_name": mt_str})

    if not prepared:
        return {"success": False, "error": "Brak prawidłowych keywords po walidacji"}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign": camp["name"], "ad_group": ag_name,
            "keywords": prepared, "count": len(prepared),
        }}

    try:
        ops = []
        for item in prepared:
            crit = AdGroupCriterion()
            crit.ad_group = f"customers/{cid}/adGroups/{ag_id}"
            crit.keyword.text = item["text"]
            crit.keyword.match_type = item["match_type"]
            crit.status = ENABLED
            ops.append(MutateOperation(
                ad_group_criterion_operation=AdGroupCriterionOperation(create=crit)
            ))

        result = ctx.client.mutate(ops, dry_run=False)

        return {"success": True, "dry_run": False,
                "campaign": camp["name"], "ad_group": ag_name,
                "added_count": len(result["results"]), "keywords": prepared}
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd dodawania keywords: {_friendly_error(e)}"}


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

def _apply_bidding_strategy(op, strategy, channel_type, mask_paths, **params):
    """Ustawia pola biddingowe na CampaignOperation per typ kampanii.

    Różne typy kampanii wymagają różnych pól API dla tego samego celu:
      Shopping:     target_roas → campaign.target_roas, target_cpa → campaign.target_cpa
      Display:      target_roas → maximize_conversion_value, target_cpa → campaign.target_cpa
      PMax/Search:  target_roas → maximize_conversion_value, target_cpa → maximize_conversions
    """
    from google.ads.googleads.v23.common.types.bidding import TargetRoas, TargetCpa

    target_roas = params.get("target_roas")
    target_cpa = params.get("target_cpa")
    cpc_bid_ceiling = params.get("cpc_bid_ceiling")
    tis_location = params.get("tis_location", "anywhere")
    tis_fraction = params.get("tis_fraction", 90.0)
    tis_ceiling = params.get("tis_ceiling")

    # --- Maximize Clicks ---
    if strategy == "maximize_clicks":
        ts = TargetSpend()
        if cpc_bid_ceiling:
            ts.cpc_bid_ceiling_micros = int(cpc_bid_ceiling * 1_000_000)
        op.update.target_spend = ts
        mask_paths.append("target_spend.target_spend_micros")
        if cpc_bid_ceiling:
            mask_paths.append("target_spend.cpc_bid_ceiling_micros")

    # --- Manual CPC ---
    elif strategy == "manual_cpc":
        op.update.manual_cpc = ManualCpc(enhanced_cpc_enabled=False)
        mask_paths.append("manual_cpc.enhanced_cpc_enabled")

    # --- Target Impression Share (tylko Search) ---
    elif strategy == "target_impression_share":
        tis = TargetImpressionShare()
        loc_map = {"anywhere": TIS_ANYWHERE, "top": 3, "absolute_top": 4}
        tis.location = loc_map.get(tis_location, TIS_ANYWHERE)
        tis.location_fraction_micros = int(tis_fraction * 10_000)
        ceiling = tis_ceiling if tis_ceiling is not None else 5.0
        tis.cpc_bid_ceiling_micros = int(ceiling * 1_000_000)
        op.update.target_impression_share = tis
        mask_paths.extend([
            "target_impression_share.location",
            "target_impression_share.location_fraction_micros",
            "target_impression_share.cpc_bid_ceiling_micros",
        ])

    # --- Max Conversion Value (bez celu ROAS) ---
    elif strategy == "max_value":
        if channel_type == "shopping":
            # Shopping nie ma natywnego max_value → fallback manual_cpc
            op.update.manual_cpc = ManualCpc(enhanced_cpc_enabled=False)
            mask_paths.append("manual_cpc.enhanced_cpc_enabled")
        else:
            mcv = MaximizeConversionValue()
            mcv.target_roas = 0
            op.update.maximize_conversion_value = mcv
            mask_paths.append("maximize_conversion_value.target_roas")

    # --- Target ROAS ---
    elif strategy == "target_roas":
        if channel_type == "shopping":
            tr = TargetRoas()
            tr.target_roas = target_roas
            op.update.target_roas = tr
            mask_paths.append("target_roas.target_roas")
        else:
            # PMax / Search / Display
            mcv = MaximizeConversionValue()
            mcv.target_roas = target_roas
            op.update.maximize_conversion_value = mcv
            mask_paths.append("maximize_conversion_value.target_roas")

    # --- Max Conversions (bez celu CPA) ---
    elif strategy == "max_conversions":
        if channel_type == "shopping":
            tc = TargetCpa()
            tc.target_cpa_micros = 0
            op.update.target_cpa = tc
            mask_paths.append("target_cpa.target_cpa_micros")
        else:
            # PMax / Search / Display
            mc = MaximizeConversions()
            mc.target_cpa_micros = 0
            op.update.maximize_conversions = mc
            mask_paths.append("maximize_conversions.target_cpa_micros")

    # --- Target CPA ---
    elif strategy == "target_cpa":
        cpa_micros = int(target_cpa * 1_000_000)
        if channel_type in ("shopping", "display"):
            tc = TargetCpa()
            tc.target_cpa_micros = cpa_micros
            op.update.target_cpa = tc
            mask_paths.append("target_cpa.target_cpa_micros")
        else:
            # PMax / Search
            mc = MaximizeConversions()
            mc.target_cpa_micros = cpa_micros
            op.update.maximize_conversions = mc
            mask_paths.append("maximize_conversions.target_cpa_micros")


def change_bidding(
    ctx, campaign: str = None, strategy: str = None,
    target_roas: float | None = None,
    target_cpa: float | None = None,
    cpc_bid_ceiling: float | None = None,
    tis_location: str = "anywhere",
    tis_fraction: float = 90.0,
    tis_ceiling: float | None = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Zmień strategię biddingu kampanii.

    Strategie: max_value, target_roas, max_conversions, target_cpa,
    maximize_clicks, manual_cpc, target_impression_share.

    Args:
        cpc_bid_ceiling: Max CPC limit (waluta konta) dla maximize_clicks.
        tis_location: 'anywhere' | 'top' | 'absolute_top' (dla target_impression_share).
        tis_fraction: Docelowy % wyświetleń (0-100, domyślnie 90).
        tis_ceiling: Max CPC limit (waluta konta) dla target_impression_share (domyślnie 5).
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
             "maximize_clicks", "manual_cpc", "target_impression_share")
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
            return {"success": False, "error": "target_roas wymagany jako mnożnik (np. 5.0 = 500%, 9.0 = 900%)"}

    if strategy == "target_cpa":
        if target_cpa is None:
            target_cpa = ctx.account.profile.target_cpa
        if target_cpa is None:
            return {"success": False, "error": f"target_cpa wymagany (w {ctx.account.currency})"}

    # Walidacja wartości target_roas/target_cpa — niezależnie od strategii
    # (bo max_value+target_roas i max_conversions+target_cpa też przekazują te wartości)
    # target_roas to mnożnik: 5.0 = 500%, 9.0 = 900%. Poniżej 1.0 = poniżej 100% → dopytaj.
    if target_roas is not None:
        if target_roas < 1.0:
            return {"success": False, "error": f"target_roas={target_roas} to {target_roas*100:.0f}% ROAS. Czy na pewno? Może chodziło o {target_roas*100:.0f}0% (target_roas={target_roas*10:.1f})? Przypomnienie: 5.0 = 500%, 9.0 = 900%."}
        if target_roas > 50:
            return {"success": False, "error": f"target_roas={target_roas} to {target_roas*100:.0f}% — podejrzanie wysoki. Czy podałeś procent zamiast mnożnika? Podaj mnożnik: 5.0 = 500%, 9.0 = 900%."}
    if target_cpa is not None and target_cpa > 5000:
        return {"success": False, "error": f"target_cpa={target_cpa} {ctx.account.currency} — podejrzanie wysoki. Czy podałeś micros zamiast waluty? Podaj w walucie: 30 = 30 {ctx.account.currency}."}

    # Current strategy + campaign type
    # Shopping i Display używają standalone pól biddingu (campaign.target_roas / target_cpa)
    # PMax i Search używają maximize_* pól
    rows = ctx.client.query(
        f"SELECT campaign.bidding_strategy_type, campaign.advertising_channel_type, campaign.id "
        f"FROM campaign WHERE campaign.id = {camp['id']}"
    )
    row = rows[0] if rows else {}
    old_strategy = row.get("bidding_strategy_type", "unknown")
    channel_type = row.get("advertising_channel_type", "unknown")
    # Aktualny target ROAS / CPA — osobne zapytania per źródło (klucze by się nadpisywały)
    old_target_roas = None
    old_target_cpa = None
    # Pobierz z obu źródeł — maximize_* i standalone
    goal_mcv = ctx.client.query(
        f"SELECT campaign.maximize_conversion_value.target_roas, "
        f"campaign.maximize_conversions.target_cpa_micros, campaign.id "
        f"FROM campaign WHERE campaign.id = {camp['id']}"
    )
    goal_std = ctx.client.query(
        f"SELECT campaign.target_roas.target_roas, "
        f"campaign.target_cpa.target_cpa_micros, campaign.id "
        f"FROM campaign WHERE campaign.id = {camp['id']}"
    )
    # Scal: weź niezerową wartość z dowolnego źródła
    goal_rows = [{}]
    if goal_mcv:
        goal_rows = goal_mcv
    if goal_std and goal_std[0]:
        for k, v in goal_std[0].items():
            if v and k != 'id':
                goal_rows[0][k] = v
    if goal_rows:
        g = goal_rows[0]
        tr = g.get("target_roas")
        if tr and float(tr) > 0:
            old_target_roas = float(tr)
        tc = g.get("target_cpa") or g.get("target_cpa_micros")
        if tc and float(tc) > 0:
            # client.query() konwertuje micros → walutę, więc może być już float
            old_target_cpa = float(tc) if float(tc) < 1_000_000 else float(tc) / 1_000_000

    # Czytelny opis obecnej strategii
    old_strategy_display = old_strategy
    if old_target_roas:
        old_strategy_display += f" (tROAS {old_target_roas*100:.0f}%)"
    elif old_target_cpa:
        old_strategy_display += f" (tCPA {old_target_cpa:.0f} {ctx.account.currency})"

    # Walidacja: strategie niedostępne per typ kampanii
    _blocked = {
        ("target_impression_share", "display"): "Target Impression Share nie jest dostępny dla Display.",
        ("target_impression_share", "performance_max"): "Target Impression Share nie jest dostępny dla PMax.",
        ("target_impression_share", "shopping"): "Target Impression Share nie jest dostępny dla Shopping.",
        ("target_cpa", "shopping"): "Standard Shopping nie obsługuje Target CPA — optymalizuje na wartość, nie liczbę konwersji.",
        ("max_conversions", "shopping"): "Standard Shopping nie obsługuje Maximize Conversions — użyj Maximize Conversion Value lub Target ROAS.",
        ("maximize_clicks", "performance_max"): "PMax nie obsługuje Maximize Clicks — użyj Maximize Conversion Value lub Target ROAS.",
        ("manual_cpc", "performance_max"): "PMax nie obsługuje Manual CPC — użyj Maximize Conversion Value lub Target ROAS.",
    }
    block_msg = _blocked.get((strategy, channel_type))
    if block_msg:
        return {"success": False, "error": block_msg}

    if dry_run:
        preview = {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "channel_type": channel_type,
            "old_strategy": old_strategy_display, "new_strategy": strategy,
            "old_target_roas": old_target_roas, "old_target_cpa": old_target_cpa,
            "target_roas": target_roas, "target_cpa": target_cpa,
        }
        if strategy == "maximize_clicks" and cpc_bid_ceiling:
            preview["cpc_bid_ceiling"] = cpc_bid_ceiling
        if strategy == "target_impression_share":
            preview["tis_location"] = tis_location
            preview["tis_fraction"] = tis_fraction
            preview["tis_ceiling"] = tis_ceiling if tis_ceiling is not None else 5.0
        return {"success": True, "dry_run": True, "preview": preview}

    try:
        op = CampaignOperation()
        op.update.resource_name = camp["resource_name"]
        mask_paths = []

        # Bidding per typ kampanii:
        #   Shopping:     target_roas/target_cpa = standalone (campaign.target_roas / campaign.target_cpa)
        #   Display:      target_roas = maximize_*, target_cpa = standalone
        #   PMax/Search:  target_roas/target_cpa = maximize_*
        _apply_bidding_strategy(
            op, strategy, channel_type, mask_paths,
            target_roas=target_roas, target_cpa=target_cpa,
            cpc_bid_ceiling=cpc_bid_ceiling,
            tis_location=tis_location, tis_fraction=tis_fraction, tis_ceiling=tis_ceiling,
        )

        op.update_mask = FieldMask(paths=mask_paths)

        ctx.client.mutate([MutateOperation(campaign_operation=op)], dry_run=False)

        return {"success": True, "dry_run": False,
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "channel_type": channel_type,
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
# 8b. CREATE DSA CAMPAIGN
# ═══════════════════════════════════════════════════════════════════

def create_dsa_campaign(
    ctx,
    name: str,
    domain: str,
    budget_daily: float,
    ads: list[dict] = None,
    ad_group_name: str = None,
    language: str = "pl",
    bidding: str = "manual_cpc",
    target_search_network: bool = False,
    status: str = "enabled",
    dry_run: bool = True,
    **kwargs,
) -> dict:
    """Utwórz kampanię DSA z ad group i reklamami DSA w jednym batchu.

    Tworzy: budżet + kampanię (z dynamic_search_ads_setting) + geo + ad group
    (SEARCH_DYNAMIC_ADS) + webpage target (all pages) + reklamy DSA.

    Args:
        ctx: BdosContext
        name: nazwa kampanii
        domain: domena strony (np. "example-shop.pl")
        budget_daily: budżet dzienny w walucie konta
        ads: lista dict z kluczami "description" i "description2" (max 90 zn. każdy)
        ad_group_name: nazwa grupy reklam (domyślnie = name)
        language: kod języka (domyślnie "pl")
        bidding: "manual_cpc" (domyślnie), "maximize_conversions" lub "maximize_conversion_value"
        target_search_network: targetuj partnerów wyszukiwania (domyślnie False)
        status: "enabled" lub "paused" (domyślnie enabled)
        dry_run: True = podgląd, False = wykonaj
    """
    _validate_kwargs("create_dsa_campaign", kwargs, {
        "campaign_id": "Tworzysz nową kampanię — nie podawaj ID",
        "budget": "Użyj: budget_daily=<kwota>",
        "headlines": "DSA nie używa nagłówków — Google generuje je ze strony",
        "descriptions": "Użyj: ads=[{'description': ..., 'description2': ...}]",
    })
    cid = _cid(ctx)

    # ── Walidacja ──
    if not name or not name.strip():
        return {"success": False, "error": "Nazwa kampanii jest wymagana"}
    if not domain or not domain.strip():
        return {"success": False, "error": "Domena jest wymagana (np. 'example.com')"}
    if budget_daily <= 0:
        return {"success": False, "error": "Budżet musi być > 0"}
    if not ads or len(ads) < 1:
        return {"success": False, "error": "Wymagana min. 1 reklama DSA w 'ads'"}

    errors = []
    for i, ad_data in enumerate(ads):
        desc1 = ad_data.get("description", "")
        desc2 = ad_data.get("description2", "")
        if not desc1:
            errors.append(f"Reklama {i+1}: brak 'description'")
        elif len(desc1) > 90:
            errors.append(f"Reklama {i+1} opis 1 za długi: {len(desc1)} zn. (max 90)")
        if not desc2:
            errors.append(f"Reklama {i+1}: brak 'description2'")
        elif len(desc2) > 90:
            errors.append(f"Reklama {i+1} opis 2 za długi: {len(desc2)} zn. (max 90)")
    if errors:
        return {"success": False, "error": "Walidacja DSA:\n" + "\n".join(f"  • {e}" for e in errors)}

    # Safety
    safety = ctx.account.safety
    if safety.require_confirm_above and budget_daily > safety.require_confirm_above:
        return {"success": False, "error": f"Budżet {budget_daily} > limit {safety.require_confirm_above} {ctx.account.currency}"}

    # Geo
    geo_targets = _detect_geo_targets(ctx)
    ad_group_name = ad_group_name or name
    campaign_status = ENABLED if status == "enabled" else PAUSED

    # Clean domain (remove protocol/trailing slash)
    domain = domain.strip().replace("https://", "").replace("http://", "").rstrip("/")

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "campaign_name": name, "budget_daily": budget_daily,
            "currency": ctx.account.currency, "bidding": bidding,
            "domain": domain, "language": language,
            "ad_group_name": ad_group_name,
            "ads": [{"description": a["description"], "description2": a["description2"]} for a in ads],
            "geo_targets": geo_targets, "status": status.upper(),
            "note": "Nagłówki i URL generowane dynamicznie przez Google ze strony",
        }

    try:
        # Temp resource names
        budget_tmp = f"customers/{cid}/campaignBudgets/-1"
        campaign_tmp = f"customers/{cid}/campaigns/-2"
        ag_tmp = f"customers/{cid}/adGroups/-3"

        # 1. Budget
        budget = CampaignBudget()
        budget.resource_name = budget_tmp
        budget.name = f"Budget: {name}"
        budget.amount_micros = int(budget_daily * 1_000_000)
        budget.delivery_method = DELIVERY_STANDARD
        budget.explicitly_shared = False

        # 2. Campaign with dynamic_search_ads_setting
        camp = Campaign()
        camp.resource_name = campaign_tmp
        camp.name = name.strip()
        camp.advertising_channel_type = SEARCH_CHANNEL
        camp.status = campaign_status
        camp.campaign_budget = budget_tmp
        camp.network_settings.target_google_search = True
        camp.network_settings.target_search_network = target_search_network
        camp.network_settings.target_content_network = False
        camp.contains_eu_political_advertising = DOES_NOT_CONTAIN_EU_POLITICAL_ADS

        # DSA settings
        camp.dynamic_search_ads_setting.domain_name = domain
        camp.dynamic_search_ads_setting.language_code = language

        # Bidding
        if bidding == "maximize_conversions":
            camp.maximize_conversions = MaximizeConversions()
        elif bidding == "maximize_conversion_value":
            camp.maximize_conversion_value = MaximizeConversionValue()
        else:
            camp.manual_cpc = ManualCpc()

        # 3. Ad Group (SEARCH_DYNAMIC_ADS)
        ag = AdGroup()
        ag.resource_name = ag_tmp
        ag.name = ad_group_name
        ag.campaign = campaign_tmp
        ag.type_ = AD_GROUP_SEARCH_DYNAMIC_ADS
        ag.status = ENABLED
        ag.cpc_bid_micros = 2_000_000  # 2 PLN default max CPC

        # 4. Geo
        geo_ops = _build_geo_operations(campaign_tmp, geo_targets)

        # 5. Webpage target — all pages
        webpage_criterion = AdGroupCriterion()
        webpage_criterion.ad_group = ag_tmp
        webpage_criterion.status = ENABLED
        webpage_criterion.webpage.criterion_name = "All pages"

        # 6. DSA Ads
        ad_ops = []
        for ad_data in ads:
            ad = AdGroupAd()
            ad.ad_group = ag_tmp
            ad.status = ENABLED
            dsa = ExpandedDynamicSearchAdInfo()
            dsa.description = ad_data["description"]
            dsa.description2 = ad_data["description2"]
            ad.ad.expanded_dynamic_search_ad = dsa
            ad_ops.append(MutateOperation(ad_group_ad_operation=AdGroupAdOperation(create=ad)))

        ops = [
            MutateOperation(campaign_budget_operation=CampaignBudgetOperation(create=budget)),
            MutateOperation(campaign_operation=CampaignOperation(create=camp)),
            MutateOperation(ad_group_operation=AdGroupOperation(create=ag)),
        ] + geo_ops + [
            MutateOperation(ad_group_criterion_operation=AdGroupCriterionOperation(create=webpage_criterion)),
        ] + ad_ops

        result = ctx.client.mutate(ops, dry_run=False)
        resp = result["response"]

        campaign_rn = resp.mutate_operation_responses[1].campaign_result.resource_name
        campaign_id = campaign_rn.split("/")[-1]

    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia kampanii DSA: {_friendly_error(e)}"}
    except Exception as e:
        return {"success": False, "error": f"Nieoczekiwany błąd: {_friendly_error(e)}"}

    try:
        _apply_label(ctx, [campaign_id])
    except (GoogleAdsException, RuntimeError):
        pass

    return {
        "success": True, "dry_run": False,
        "campaign_id": campaign_id, "campaign_name": name,
        "budget_daily": budget_daily, "currency": ctx.account.currency,
        "domain": domain, "language": language,
        "bidding": bidding, "ad_group_name": ad_group_name,
        "ads_count": len(ads),
        "geo_targets": geo_targets,
        "status": status.upper(),
    }


# ═══════════════════════════════════════════════════════════════════
# 9. MANAGE LISTING GROUPS
# ═══════════════════════════════════════════════════════════════════

def manage_listing_groups(
    ctx,
    campaign: str = None,
    product_types: list[str] = None,
    item_ids: list[str] = None,
    action: str = "exclude",
    asset_group: str | None = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Zmień status filtrów produktów w PMax (exclude/include product types lub item IDs).

    Zamienia UNIT_INCLUDED ↔ UNIT_EXCLUDED na istniejących listing group filters.
    Operacja atomic: remove old + create new w jednym mutate.

    Tryby:
    - product_types=['panele winylowe'] — filtruje po product_type
    - item_ids=['17390', '17391'] — filtruje po product_item_id
    """
    _validate_kwargs("manage_listing_groups", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "types": "Użyj: product_types=[<lista>]",
        "asset_group_id": "Użyj: asset_group=<nazwa lub ID>",
        "asset_group_name": "Użyj: asset_group=<nazwa lub ID>",
        "item_id": "Użyj: item_ids=[<lista>]",
    })
    if not campaign:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if not product_types and not item_ids:
        return {"success": False, "error": "Podaj product_types=[...] lub item_ids=[...]"}
    if product_types and item_ids:
        return {"success": False, "error": "Podaj product_types LUB item_ids, nie oba naraz"}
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

    # --- Determine mode: product_type vs item_id ---
    use_item_ids = bool(item_ids)

    # --- Read current listing group filters ---
    if use_item_ids:
        filters_raw = ctx.client.query(
            f"SELECT asset_group_listing_group_filter.resource_name, "
            f"asset_group_listing_group_filter.type, "
            f"asset_group_listing_group_filter.case_value.product_item_id.value, "
            f"asset_group_listing_group_filter.parent_listing_group_filter "
            f"FROM asset_group_listing_group_filter "
            f"WHERE asset_group.id = {ag_id}"
        )
    else:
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

    if use_item_ids:
        # --- item_id mode ---
        for item_id in item_ids:
            item_id = str(item_id).strip()
            matched_filter = None
            for f in filters_raw:
                f_type = f.get("asset_group_listing_group_filter_type")
                if f_type == SUBDIVISION:
                    continue
                f_value = str(f.get("value", "") or "").strip()
                if f_value == item_id:
                    matched_filter = f
                    break

            if matched_filter is None:
                return {"success": False, "error":
                        f"Nie znaleziono item_id '{item_id}' w listing group filters kampanii '{camp['name']}'."}

            cur_type = matched_filter.get("asset_group_listing_group_filter_type")
            if cur_type == target_type:
                skipped.append({
                    "item_id": item_id,
                    "reason": f"już {'EXCLUDED' if action == 'exclude' else 'INCLUDED'}",
                })
            else:
                changes.append({
                    "matched_value": item_id,
                    "old_type": "INCLUDED" if cur_type == UNIT_INCLUDED else "EXCLUDED",
                    "new_type": "EXCLUDED" if action == "exclude" else "INCLUDED",
                    "resource_name": matched_filter.get("resource_name", ""),
                    "parent": matched_filter.get("parent_listing_group_filter", ""),
                    "dimension": "item_id",
                })
    else:
        # --- product_type mode (original) ---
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
                    "dimension": "product_type",
                })

    label_key = "item_id" if use_item_ids else "product_type"

    if not changes:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_name": camp["name"], "asset_group": ag_name,
            "action": action, "changes": [], "skipped": skipped,
            "message": f"Brak zmian — wszystkie {label_key}s już mają żądany status",
        }}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "asset_group": ag_name, "action": action,
            "changes": [{label_key: c["matched_value"],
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
            if c.get("dimension") == "item_id":
                dim.product_item_id = ListingGroupFilterDimension.ProductItemId(
                    value=c["matched_value"]
                )
            else:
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
            "changes": [{label_key: c["matched_value"],
                         "old": c["old_type"], "new": c["new_type"]} for c in changes],
            "skipped": skipped,
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany filtrów: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# SITELINKS
# ═══════════════════════════════════════════════════════════════════

def create_sitelinks(
    ctx,
    sitelinks: list[dict],
    campaigns: list[str],
    dry_run: bool = True,
) -> dict:
    """Utwórz sitelink assets i przypisz do kampanii.

    Args:
        ctx: BdosContext
        sitelinks: lista dict z kluczami:
            - link_text (str, wymagany): tekst linku
            - url (str, wymagany): docelowy URL
            - description1 (str, opcjonalny): opis 1
            - description2 (str, opcjonalny): opis 2
        campaigns: lista nazw lub ID kampanii
        dry_run: True = podgląd, False = wykonaj

    Returns:
        dict z success, created_assets, assignments
    """
    if not sitelinks:
        return {"success": False, "error": "Brak sitelinków do utworzenia"}
    if not campaigns:
        return {"success": False, "error": "Brak kampanii do przypisania"}

    cid = _cid(ctx)

    # Walidacja sitelinków
    for i, sl in enumerate(sitelinks):
        if not sl.get("link_text"):
            return {"success": False, "error": f"Sitelink #{i+1}: brak link_text"}
        if not sl.get("url"):
            return {"success": False, "error": f"Sitelink #{i+1}: brak url"}
        if len(sl["link_text"]) > 25:
            return {"success": False, "error": f"Sitelink #{i+1}: link_text max 25 znaków (jest {len(sl['link_text'])})"}

    # Resolve kampanii
    resolved = []
    for ref in campaigns:
        camp = _resolve_campaign(ctx, str(ref))
        resolved.append(camp)

    # Buduj operacje — assety z temp resource names
    ops = []
    for i, sl in enumerate(sitelinks):
        asset = Asset()
        asset.resource_name = f"customers/{cid}/assets/{-(i + 1)}"
        asset.sitelink_asset.link_text = sl["link_text"]
        if sl.get("description1"):
            asset.sitelink_asset.description1 = sl["description1"]
        if sl.get("description2"):
            asset.sitelink_asset.description2 = sl["description2"]
        asset.final_urls.append(sl["url"])
        ops.append(MutateOperation(asset_operation=AssetOperation(create=asset)))

    # Przypisania do kampanii
    assignments = []
    for camp in resolved:
        for i in range(len(sitelinks)):
            ca = CampaignAsset()
            ca.campaign = f"customers/{cid}/campaigns/{camp['id']}"
            ca.asset = f"customers/{cid}/assets/{-(i + 1)}"
            ca.field_type = FIELD_TYPE_SITELINK
            ops.append(MutateOperation(
                campaign_asset_operation=CampaignAssetOperation(create=ca)
            ))
            assignments.append({
                "campaign": camp["name"],
                "sitelink": sitelinks[i]["link_text"],
            })

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "operations": len(ops),
            "sitelinks": [sl["link_text"] for sl in sitelinks],
            "campaigns": [c["name"] for c in resolved],
            "assignments": assignments,
        }

    try:
        result = ctx.client.mutate(ops, dry_run=False)
        return {
            "success": True, "dry_run": False,
            "operations": len(result["results"]),
            "sitelinks": [sl["link_text"] for sl in sitelinks],
            "campaigns": [c["name"] for c in resolved],
            "assignments": assignments,
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia sitelinków: {_friendly_error(e)}"}


def update_sitelink_status(
    ctx,
    asset_id: int,
    campaigns: list[str] | None = None,
    status: str = "PAUSED",
    dry_run: bool = True,
) -> dict:
    """Zmień status sitelink asset na kampaniach.

    Args:
        ctx: BdosContext
        asset_id: ID sitelink assetu
        campaigns: lista nazw/ID kampanii (None = wszystkie z tym sitelinkiem)
        status: 'PAUSED' lub 'ENABLED'
        dry_run: True = podgląd, False = wykonaj

    Returns:
        dict z success, changed
    """
    status_map = {"PAUSED": ASSET_LINK_PAUSED, "ENABLED": ASSET_LINK_ENABLED}
    if status.upper() not in status_map:
        return {"success": False, "error": f"Status musi być PAUSED lub ENABLED, nie '{status}'"}
    target_status = status_map[status.upper()]

    cid = _cid(ctx)

    # Znajdź przypisania tego assetu
    rows = ctx.client.query(
        f"SELECT campaign.id, campaign.name, campaign_asset.status, "
        f"campaign_asset.resource_name "
        f"FROM campaign_asset "
        f"WHERE campaign_asset.field_type = 'SITELINK' "
        f"AND asset.id = {asset_id}"
    )
    if not rows:
        return {"success": False, "error": f"Sitelink {asset_id} nie jest przypisany do żadnej kampanii"}

    # Filtruj po kampaniach jeśli podano
    if campaigns:
        resolved_ids = set()
        for ref in campaigns:
            camp = _resolve_campaign(ctx, str(ref))
            resolved_ids.add(camp["id"])
        rows = [r for r in rows if r["id"] in resolved_ids]
        if not rows:
            return {"success": False, "error": "Sitelink nie jest przypisany do podanych kampanii"}

    # Filtruj — zmieniaj tylko te, które mają inny status
    to_change = [r for r in rows if r["campaign_asset_status"] != target_status]
    if not to_change:
        return {
            "success": True, "dry_run": dry_run,
            "changed": [], "message": f"Wszystkie już mają status {status.upper()}",
        }

    ops = []
    changed = []
    for r in to_change:
        ca = CampaignAsset()
        ca.resource_name = r["resource_name"]
        ca.status = target_status
        op = MutateOperation(
            campaign_asset_operation=CampaignAssetOperation(update=ca)
        )
        op.campaign_asset_operation.update_mask.CopyFrom(FieldMask(paths=["status"]))
        ops.append(op)
        changed.append({"campaign": r["name"], "old_status": r["campaign_asset_status"]})

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "operations": len(ops),
            "new_status": status.upper(),
            "changed": changed,
        }

    try:
        result = ctx.client.mutate(ops, dry_run=False)
        return {
            "success": True, "dry_run": False,
            "operations": len(result["results"]),
            "new_status": status.upper(),
            "changed": changed,
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany statusu sitelinków: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# CALLOUTS
# ═══════════════════════════════════════════════════════════════════

def create_callouts(
    ctx,
    callouts: list[str],
    campaigns: list[str],
    dry_run: bool = True,
) -> dict:
    """Utwórz callout assets i przypisz do kampanii.

    Args:
        ctx: BdosContext
        callouts: lista tekstów callout (max 25 znaków każdy)
        campaigns: lista nazw lub ID kampanii
        dry_run: True = podgląd, False = wykonaj

    Returns:
        dict z success, callouts, campaigns
    """
    if not callouts:
        return {"success": False, "error": "Brak calloutów do utworzenia"}
    if not campaigns:
        return {"success": False, "error": "Brak kampanii do przypisania"}

    cid = _cid(ctx)

    # Walidacja
    for i, text in enumerate(callouts):
        if not text.strip():
            return {"success": False, "error": f"Callout #{i+1}: pusty tekst"}
        if len(text) > 25:
            return {"success": False, "error": f"Callout #{i+1}: max 25 znaków (jest {len(text)}): '{text}'"}

    # Resolve kampanii
    resolved = []
    for ref in campaigns:
        camp = _resolve_campaign(ctx, str(ref))
        resolved.append(camp)

    # Buduj operacje — assety z temp resource names
    ops = []
    for i, text in enumerate(callouts):
        asset = Asset()
        asset.resource_name = f"customers/{cid}/assets/{-(i + 1)}"
        asset.callout_asset.callout_text = text.strip()
        ops.append(MutateOperation(asset_operation=AssetOperation(create=asset)))

    # Przypisania do kampanii (field_type CALLOUT = 11)
    FIELD_TYPE_CALLOUT = 11
    assignments = []
    for camp in resolved:
        for i in range(len(callouts)):
            ca = CampaignAsset()
            ca.campaign = f"customers/{cid}/campaigns/{camp['id']}"
            ca.asset = f"customers/{cid}/assets/{-(i + 1)}"
            ca.field_type = FIELD_TYPE_CALLOUT
            ops.append(MutateOperation(
                campaign_asset_operation=CampaignAssetOperation(create=ca)
            ))
            assignments.append({
                "campaign": camp["name"],
                "callout": callouts[i],
            })

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "operations": len(ops),
            "callouts": callouts,
            "campaigns": [c["name"] for c in resolved],
            "assignments": assignments,
        }

    try:
        result = ctx.client.mutate(ops, dry_run=False)
        return {
            "success": True, "dry_run": False,
            "operations": len(result["results"]),
            "callouts": callouts,
            "campaigns": [c["name"] for c in resolved],
            "assignments": assignments,
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia calloutów: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# STANDARD SHOPPING
# ═══════════════════════════════════════════════════════════════════

def create_shopping_campaign(
    ctx,
    name: str,
    budget_daily: float,
    merchant_id: int | None = None,
    bidding: str = "manual_cpc",
    target_roas: float | None = None,
    priority: int = 0,
    dry_run: bool = True,
) -> dict:
    """Utwórz Standard Shopping campaign (catch-all).

    Tworzy: budżet + kampanię + ad group + listing group (all products).

    Args:
        ctx: BdosContext
        name: nazwa kampanii
        budget_daily: budżet dzienny w walucie konta
        merchant_id: ID Merchant Center (None = auto-detect z istniejących kampanii)
        bidding: strategia biddingu — "manual_cpc", "max_clicks", "target_roas"
        target_roas: docelowy ROAS jako mnożnik (np. 9.0 = 900%). Tylko przy bidding="target_roas"
        priority: priorytet kampanii (0=low, 1=medium, 2=high)
        dry_run: True = podgląd, False = wykonaj

    Returns:
        dict z success, campaign_name, campaign_id
    """
    if not name.strip():
        return {"success": False, "error": "Brak nazwy kampanii"}
    if budget_daily <= 0:
        return {"success": False, "error": "Budżet musi być > 0"}
    if priority not in (0, 1, 2):
        return {"success": False, "error": "Priorytet: 0 (low), 1 (medium), 2 (high)"}
    VALID_BIDDING = ("manual_cpc", "max_clicks", "target_roas")
    if bidding not in VALID_BIDDING:
        return {"success": False, "error": f"Nieznana strategia: {bidding}. Dostępne: {VALID_BIDDING}"}
    if bidding == "target_roas" and target_roas is None:
        return {"success": False, "error": "target_roas wymagany jako mnożnik (np. 5.0 = 500%)"}

    cid = _cid(ctx)

    # Auto-detect merchant_id
    if merchant_id is None:
        merchant_id = _detect_merchant_id(ctx)
        if not merchant_id:
            return {"success": False, "error": "Nie znaleziono merchant_id — podaj ręcznie"}

    # Temp resource names
    budget_tmp = f"customers/{cid}/campaignBudgets/-1"
    campaign_tmp = f"customers/{cid}/campaigns/-2"
    ad_group_tmp = f"customers/{cid}/adGroups/-3"

    # 1. Budget (dedykowany, NIE współdzielony)
    budget = CampaignBudget()
    budget.resource_name = budget_tmp
    budget.name = f"Budget: {name}"
    budget.amount_micros = int(budget_daily * 1_000_000)
    budget.delivery_method = DELIVERY_STANDARD
    budget.explicitly_shared = False

    # 2. Campaign
    camp = Campaign()
    camp.resource_name = campaign_tmp
    camp.name = name.strip()
    camp.advertising_channel_type = SHOPPING_CHANNEL
    camp.status = ENABLED
    camp.campaign_budget = budget_tmp
    camp.shopping_setting.merchant_id = merchant_id
    camp.shopping_setting.campaign_priority = priority

    # EU political advertising — wymagane pole
    camp.contains_eu_political_advertising = DOES_NOT_CONTAIN_EU_POLITICAL_ADS

    # Bidding
    if bidding == "target_roas":
        camp.target_roas.target_roas = target_roas  # mnożnik: 9.0 = 900%
    elif bidding == "max_clicks":
        camp.target_spend.target_spend_micros = 0  # Maximize Clicks bez limitu
    else:
        camp.manual_cpc.CopyFrom(ManualCpc())

    # 3. Ad Group (SHOPPING_PRODUCT_ADS)
    ag = AdGroup()
    ag.resource_name = ad_group_tmp
    ag.name = f"AG: {name}"
    ag.campaign = campaign_tmp
    ag.type_ = AD_GROUP_SHOPPING_PRODUCT
    ag.status = ENABLED

    # 4. Listing Group — catch-all (all products)
    criterion = AdGroupCriterion()
    criterion.ad_group = ad_group_tmp
    criterion.status = ENABLED
    criterion.listing_group.type_ = LISTING_GROUP_UNIT
    criterion.cpc_bid_micros = 1_000_000  # 1 PLN default (tROAS/bidding overrides)

    # Geo targeting — auto-detect z istniejących kampanii lub fallback Polska
    geo_targets = _detect_geo_targets(ctx)
    geo_ops = _build_geo_operations(campaign_tmp, geo_targets)

    ops = [
        MutateOperation(campaign_budget_operation=CampaignBudgetOperation(create=budget)),
        MutateOperation(campaign_operation=CampaignOperation(create=camp)),
        MutateOperation(ad_group_operation=AdGroupOperation(create=ag)),
        MutateOperation(ad_group_criterion_operation=AdGroupCriterionOperation(create=criterion)),
    ] + geo_ops

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "operations": len(ops),
            "campaign_name": name,
            "budget_daily": budget_daily,
            "merchant_id": merchant_id,
            "bidding": {"max_clicks": "Maximize Clicks", "target_roas": f"Target ROAS {target_roas*100:.0f}%" if target_roas else "Target ROAS", "manual_cpc": "Manual CPC"}.get(bidding, bidding),
            "priority": priority,
            "geo_targets": geo_targets,
        }

    try:
        result = ctx.client.mutate(ops, dry_run=False)
        camp_rn = result["response"].mutate_operation_responses[1].campaign_result.resource_name
        camp_id = camp_rn.split("/")[-1]

        _apply_label(ctx, [camp_id])

        result = {
            "success": True, "dry_run": False,
            "campaign_name": name,
            "campaign_id": camp_id,
            "budget_daily": budget_daily,
            "merchant_id": merchant_id,
            "bidding": {"max_clicks": "Maximize Clicks", "target_roas": f"Target ROAS {target_roas*100:.0f}%" if target_roas else "Target ROAS", "manual_cpc": "Manual CPC"}.get(bidding, bidding),
            "priority": priority,
        }

        # Post-create: weryfikacja geo
        geo_warning = _verify_campaign_geo(ctx, camp_id)
        if geo_warning:
            result["geo_warning"] = geo_warning["warning"]

        return result
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia Shopping: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# EXCLUDE MOBILE APP CATEGORIES
# ═══════════════════════════════════════════════════════════════════

# Pełna lista kategorii mobile app (Google Play + Apple App Store)
# Google Play (Android): 60001-60062
# Apple App Store (iOS): 60501-60587
ALL_MOBILE_APP_CATEGORIES = [
    # Google Play
    60001, 60002, 60003, 60004, 60005, 60006, 60007, 60008, 60009, 60010,
    60011, 60013, 60014, 60015, 60016, 60017, 60018, 60019, 60020, 60021,
    60022, 60023, 60024, 60025, 60026, 60028, 60029, 60030, 60031, 60033,
    60034, 60036, 60037, 60038, 60039, 60040, 60041, 60042, 60043, 60044,
    60045, 60046, 60047, 60048, 60049, 60050, 60051, 60052, 60053, 60054,
    60055, 60056, 60057, 60058, 60059, 60060, 60061, 60062,
    # Apple App Store
    60501, 60502, 60503, 60504, 60505, 60506, 60507, 60508, 60509, 60510,
    60511, 60512, 60513, 60514, 60515, 60516, 60517, 60518, 60519, 60520,
    60521, 60522, 60523, 60524, 60525, 60526, 60527, 60528, 60529, 60530,
    60531, 60532, 60533, 60534, 60535, 60536, 60537, 60538, 60539, 60540,
    60541, 60542, 60543, 60544, 60545, 60546, 60547, 60548, 60549, 60550,
    60551, 60552, 60553, 60554, 60555, 60556, 60557, 60558, 60559, 60560,
    60561, 60562, 60563, 60564, 60565, 60566, 60567, 60568, 60569, 60570,
    60571, 60572, 60573, 60574, 60575, 60576, 60577, 60578, 60579, 60580,
    60581, 60582, 60583, 60584, 60585, 60586, 60587,
]


def exclude_mobile_apps(ctx, dry_run: bool = True) -> dict:
    """Wyklucz WSZYSTKIE kategorie aplikacji mobilnych na poziomie konta.

    Wykluczenia na poziomie CustomerNegativeCriterion — dotyczą całego konta.
    Pomija kategorie już wykluczone. Google Play (58 kat.) + App Store (87 kat.).
    """
    cid = _cid(ctx)

    # Sprawdź już wykluczone
    existing = ctx.client.query(
        "SELECT customer_negative_criterion.mobile_app_category.mobile_app_category_constant "
        "FROM customer_negative_criterion "
        "WHERE customer_negative_criterion.type = 'MOBILE_APP_CATEGORY'",
        cid,
    )
    existing_ids = set()
    for r in existing:
        rn = r.get("mobile_app_category_constant", "")
        if rn:
            try:
                existing_ids.add(int(rn.split("/")[-1]))
            except (ValueError, IndexError):
                pass

    to_exclude = [cat for cat in ALL_MOBILE_APP_CATEGORIES if cat not in existing_ids]

    if not to_exclude:
        return {
            "success": True, "dry_run": dry_run,
            "message": "Wszystkie kategorie mobile app są już wykluczone",
            "already_excluded": len(existing_ids),
            "added": 0,
        }

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "already_excluded": len(existing_ids),
            "to_exclude": len(to_exclude),
            "total_after": len(existing_ids) + len(to_exclude),
        }

    # Buduj operacje
    ops = []
    for cat_id in to_exclude:
        criterion = CustomerNegativeCriterion()
        criterion.mobile_app_category.mobile_app_category_constant = (
            f"mobileAppCategoryConstants/{cat_id}"
        )
        ops.append(MutateOperation(
            customer_negative_criterion_operation=CustomerNegativeCriterionOperation(
                create=criterion
            )
        ))

    try:
        result = ctx.client.mutate(ops, dry_run=False)
        return {
            "success": True, "dry_run": False,
            "already_excluded": len(existing_ids),
            "added": len(result["results"]),
            "total": len(existing_ids) + len(result["results"]),
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd wykluczania mobile apps: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# CHANGE GEO TARGETING TYPE
# ═══════════════════════════════════════════════════════════════════

# GeoTargetTypeSetting enums (v23)
GEO_PRESENCE = 7
GEO_PRESENCE_OR_INTEREST = 5
GEO_SEARCH_INTEREST = 6

_GEO_TYPE_MAP = {
    "presence": GEO_PRESENCE,
    "presence_or_interest": GEO_PRESENCE_OR_INTEREST,
    "search_interest": GEO_SEARCH_INTEREST,
}
_GEO_TYPE_NAMES = {v: k.upper() for k, v in _GEO_TYPE_MAP.items()}


def change_geo_targeting(ctx, campaigns: list[str], geo_type: str = "presence",
                         dry_run: bool = True) -> dict:
    """Zmień positive_geo_target_type na kampaniach.

    Args:
        ctx: BdosContext
        campaigns: lista nazw lub ID kampanii
        geo_type: "presence" | "presence_or_interest" | "search_interest"
        dry_run: True = tylko podgląd

    Returns:
        dict z success, preview/results
    """
    if geo_type not in _GEO_TYPE_MAP:
        return {"success": False, "error": f"Nieznany geo_type: '{geo_type}'. Dozwolone: {list(_GEO_TYPE_MAP.keys())}"}

    target_value = _GEO_TYPE_MAP[geo_type]
    resolved = []
    errors = []
    skipped = []

    for ref in campaigns:
        try:
            camp = _resolve_campaign(ctx, ref)
            resolved.append(camp)
        except ValueError as e:
            errors.append(str(e))

    if errors:
        return {"success": False, "error": "Nie znaleziono kampanii:\n" + "\n".join(errors)}

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "preview": [
                {"campaign": c["name"], "campaign_id": c["id"],
                 "action": f"geo_type -> {geo_type.upper()}"}
                for c in resolved
            ],
        }

    ops = []
    for camp in resolved:
        campaign = Campaign()
        campaign.resource_name = camp["resource_name"]
        campaign.geo_target_type_setting.positive_geo_target_type = target_value

        op = CampaignOperation(
            update=campaign,
            update_mask=FieldMask(paths=["geo_target_type_setting.positive_geo_target_type"]),
        )
        ops.append(MutateOperation(campaign_operation=op))

    try:
        ctx.client.mutate(ops, dry_run=False)
        return {
            "success": True, "dry_run": False,
            "changed": len(ops),
            "geo_type": geo_type.upper(),
            "campaigns": [c["name"] for c in resolved],
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany geo: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# 18. CHANGE ASSET AUTOMATION (PMax)
# ═══════════════════════════════════════════════════════════════════

# AssetAutomationType enums (v23)
ASSET_AUTO_TEXT = 2                        # TEXT_ASSET_AUTOMATION
ASSET_AUTO_VERTICAL_VIDEOS = 3             # GENERATE_VERTICAL_YOUTUBE_VIDEOS
ASSET_AUTO_SHORTER_VIDEOS = 4              # GENERATE_SHORTER_YOUTUBE_VIDEOS
ASSET_AUTO_LANDING_PAGE_PREVIEW = 5        # GENERATE_LANDING_PAGE_PREVIEW
ASSET_AUTO_ENHANCED_VIDEOS = 6             # GENERATE_ENHANCED_YOUTUBE_VIDEOS
ASSET_AUTO_IMAGE_ENHANCEMENT = 7           # GENERATE_IMAGE_ENHANCEMENT
ASSET_AUTO_IMAGE_EXTRACTION = 9            # GENERATE_IMAGE_EXTRACTION
ASSET_AUTO_DESIGN_VERSIONS = 10            # GENERATE_DESIGN_VERSIONS_FOR_IMAGES
ASSET_AUTO_FINAL_URL_EXPANSION = 11        # FINAL_URL_EXPANSION_TEXT_ASSET_AUTOMATION
ASSET_AUTO_VIDEOS_FROM_ASSETS = 12         # GENERATE_VIDEOS_FROM_OTHER_ASSETS

# AssetAutomationStatus enums
ASSET_AUTO_OPTED_IN = 2
ASSET_AUTO_OPTED_OUT = 3

ASSET_AUTOMATION_TYPES = {
    "text": ASSET_AUTO_TEXT,
    "image_extraction": ASSET_AUTO_IMAGE_EXTRACTION,
    "final_url_expansion": ASSET_AUTO_FINAL_URL_EXPANSION,
    "vertical_videos": ASSET_AUTO_VERTICAL_VIDEOS,
    "shorter_videos": ASSET_AUTO_SHORTER_VIDEOS,
    "landing_page_preview": ASSET_AUTO_LANDING_PAGE_PREVIEW,
    "enhanced_videos": ASSET_AUTO_ENHANCED_VIDEOS,
    "image_enhancement": ASSET_AUTO_IMAGE_ENHANCEMENT,
    "design_versions": ASSET_AUTO_DESIGN_VERSIONS,
    "videos_from_assets": ASSET_AUTO_VIDEOS_FROM_ASSETS,
}

# Typy potwierdzone jako działające na PMax — "all" wysyła te
# (vertical_videos, shorter_videos, videos_from_assets, landing_page_preview
#  są odrzucane przez API z "enum value is not permitted" na kampaniach bez wideo)
ASSET_AUTOMATION_SAFE = [
    "text", "final_url_expansion", "image_extraction",
    "image_enhancement", "design_versions", "enhanced_videos",
]


def change_asset_automation(
    ctx,
    campaign: str = None,
    automation_type: str | list = "all",
    enabled: bool = False,
    dry_run: bool = True,
    **kwargs,
) -> dict:
    """Włącz/wyłącz optymalizację komponentów (asset automation) w kampanii PMax.

    Args:
        ctx: BdosContext
        campaign: nazwa lub ID kampanii PMax
        automation_type: "all" (domyślnie — wyłącza/włącza wszystko), konkretny typ
                         (np. "text", "image_enhancement") lub lista typów
        enabled: True = włącz, False = wyłącz
        dry_run: True = podgląd, False = wykonaj
    """
    _validate_kwargs("change_asset_automation", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}

    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    # Sprawdź typ kampanii (resolve nie zwraca type)
    type_rows = ctx.client.query(
        f"SELECT campaign.advertising_channel_type FROM campaign WHERE campaign.id = {camp['id']}"
    )
    camp_type = type_rows[0].get("advertising_channel_type", "") if type_rows else ""
    if camp_type.lower() != "performance_max":
        return {"success": False, "error": f"Kampania '{camp['name']}' nie jest PMax (typ: {camp_type})"}

    status = ASSET_AUTO_OPTED_IN if enabled else ASSET_AUTO_OPTED_OUT
    status_label = "OPTED_IN" if enabled else "OPTED_OUT"

    if automation_type == "all":
        types_to_set = [(t, ASSET_AUTOMATION_TYPES[t]) for t in ASSET_AUTOMATION_SAFE]
    elif isinstance(automation_type, list):
        types_to_set = []
        for t in automation_type:
            if t not in ASSET_AUTOMATION_TYPES:
                return {"success": False, "error": f"Nieznany typ: '{t}'. Dozwolone: {list(ASSET_AUTOMATION_TYPES.keys())}"}
            types_to_set.append((t, ASSET_AUTOMATION_TYPES[t]))
    elif automation_type in ASSET_AUTOMATION_TYPES:
        types_to_set = [(automation_type, ASSET_AUTOMATION_TYPES[automation_type])]
    else:
        return {"success": False, "error": f"Nieznany typ: '{automation_type}'. Dozwolone: {list(ASSET_AUTOMATION_TYPES.keys())} lub 'all'"}

    if dry_run:
        return {
            "success": True, "dry_run": True, "preview": {
                "campaign_id": camp["id"], "campaign_name": camp["name"],
                "action": "CHANGE_ASSET_AUTOMATION",
                "types": [t[0] for t in types_to_set],
                "new_status": status_label,
            },
        }

    try:
        campaign_obj = Campaign()
        campaign_obj.resource_name = camp["resource_name"]

        # Proto-plus: use pb() to access raw protobuf, then .add() works
        pb = Campaign.pb(campaign_obj)
        for type_name, type_enum in types_to_set:
            setting = pb.asset_automation_settings.add()
            setting.asset_automation_type = type_enum
            setting.asset_automation_status = status

        op = CampaignOperation(
            update=campaign_obj,
            update_mask=FieldMask(paths=["asset_automation_settings"]),
        )

        ctx.client.mutate([MutateOperation(campaign_operation=op)], dry_run=False)

        return {
            "success": True, "dry_run": False,
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "types": [t[0] for t in types_to_set],
            "new_status": status_label,
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany asset automation: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# CREATE PORTFOLIO BIDDING STRATEGY + ASSIGN TO CAMPAIGN
# ═══════════════════════════════════════════════════════════════════

def create_portfolio_bidding(
    ctx, name: str = None, strategy: str = None,
    campaign: str = None,
    target_roas: float | None = None,
    target_cpa: float | None = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Utwórz portfolio bidding strategy i przypisz do kampanii.

    Strategie: target_roas, max_value, max_conversions, target_cpa.
    target_roas jako mnożnik (np. 5.0 = 500%, 9.0 = 900%). Wartość idzie wprost do API.
    target_cpa w walucie konta.
    """
    _validate_kwargs("create_portfolio_bidding", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "bid_strategy": "Użyj: strategy=<target_roas|max_value|...>",
        "roas": "Użyj: target_roas=<wartość>",
        "cpa": "Użyj: target_cpa=<wartość>",
    })
    if name is None:
        return {"success": False, "error": "Parametr 'name' jest wymagany (nazwa strategii)"}
    if strategy is None:
        return {"success": False, "error": "Parametr 'strategy' jest wymagany (target_roas|max_value|max_conversions|target_cpa)"}
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID kampanii)"}

    VALID = ("target_roas", "max_value", "max_conversions", "target_cpa")
    if strategy not in VALID:
        return {"success": False, "error": f"Nieznana strategia: {strategy}. Dostępne: {VALID}"}

    if strategy == "target_roas" and target_roas is None:
        return {"success": False, "error": "target_roas wymagany jako mnożnik (np. 5.0 = 500%, 9.0 = 900%)"}
    if strategy == "target_cpa" and target_cpa is None:
        return {"success": False, "error": f"target_cpa wymagany (w {ctx.account.currency})"}
    # Walidacja wartości — niezależnie od strategii (max_value+target_roas też przekazuje)
    if target_roas is not None:
        if target_roas < 1.0:
            return {"success": False, "error": f"target_roas={target_roas} to {target_roas*100:.0f}% ROAS. Czy na pewno? Może chodziło o {target_roas*100:.0f}0% (target_roas={target_roas*10:.1f})? Przypomnienie: 5.0 = 500%, 9.0 = 900%."}
        if target_roas > 50:
            return {"success": False, "error": f"target_roas={target_roas} to {target_roas*100:.0f}% — podejrzanie wysoki. Czy podałeś procent zamiast mnożnika? Podaj mnożnik: 5.0 = 500%, 9.0 = 900%."}
    if target_cpa is not None and target_cpa > 5000:
        return {"success": False, "error": f"target_cpa={target_cpa} {ctx.account.currency} — podejrzanie wysoki. Czy podałeś micros zamiast waluty? Podaj w walucie: 30 = 30 {ctx.account.currency}."}

    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "strategy_name": name,
            "strategy_type": strategy,
            "target_roas": target_roas,
            "target_cpa": target_cpa,
            "campaign_id": camp["id"],
            "campaign_name": camp["name"],
        }}

    try:
        customer_id = ctx.customer_id
        bs_tmp = f"customers/{customer_id}/biddingStrategies/-1"

        # 1. Create portfolio bidding strategy
        bs = BiddingStrategy()
        bs.resource_name = bs_tmp
        bs.name = name

        if strategy == "target_roas":
            mcv = MaximizeConversionValue()
            mcv.target_roas = target_roas  # mnożnik: 5.0 = 500%
            bs.maximize_conversion_value = mcv
        elif strategy == "max_value":
            mcv = MaximizeConversionValue()
            mcv.target_roas = 0
            bs.maximize_conversion_value = mcv
        elif strategy == "max_conversions":
            mc = MaximizeConversions()
            mc.target_cpa_micros = 0
            bs.maximize_conversions = mc
        elif strategy == "target_cpa":
            mc = MaximizeConversions()
            mc.target_cpa_micros = int(target_cpa * 1_000_000)
            bs.maximize_conversions = mc

        bs_op = MutateOperation(
            bidding_strategy_operation=BiddingStrategyOperation(create=bs)
        )

        # 2. Assign to campaign
        camp_obj = Campaign()
        camp_obj.resource_name = camp["resource_name"]
        camp_obj.bidding_strategy = bs_tmp

        camp_op = MutateOperation(
            campaign_operation=CampaignOperation(
                update=camp_obj,
                update_mask=FieldMask(paths=["bidding_strategy"]),
            )
        )

        ctx.client.mutate([bs_op, camp_op], dry_run=False)

        return {
            "success": True, "dry_run": False,
            "strategy_name": name,
            "strategy_type": strategy,
            "target_roas": target_roas,
            "target_cpa": target_cpa,
            "campaign_id": camp["id"],
            "campaign_name": camp["name"],
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd tworzenia portfolio bidding: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# TOGGLE AI MAX FOR SEARCH
# ═══════════════════════════════════════════════════════════════════

def toggle_ai_max(
    ctx, campaign: str = None, enable: bool = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Włącz lub wyłącz AI Max for Search na kampanii.

    GAQL do odczytu:
        campaign.ai_max_setting.enable_ai_max (bool)
        campaign.ai_max_setting.bundling_required (enum: 0=unspecified, 3=required)

    UWAGA: odczyt przez proto obiekt (response.campaign.ai_max_setting)
    może zwracać False nawet gdy AI Max jest włączony. Zawsze używaj GAQL
    z pełną ścieżką do pola.
    """
    _validate_kwargs("toggle_ai_max", kwargs, {
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "ai_max": "Użyj: enable=True/False",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany (nazwa lub ID)"}
    if enable is None:
        return {"success": False, "error": "Parametr 'enable' jest wymagany (True/False)"}

    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    cid = _cid(ctx)

    # Check current state via GAQL (nie proto — proto może zwracać False błędnie)
    rows = ctx.client.query(
        f"SELECT campaign.ai_max_setting.enable_ai_max, "
        f"campaign.ai_max_setting.bundling_required, "
        f"campaign.advertising_channel_type "
        f"FROM campaign WHERE campaign.id = {camp['id']}"
    )
    if not rows:
        return {"success": False, "error": "Nie znaleziono kampanii"}

    current = rows[0]
    is_search = current.get("advertising_channel_type") == "search"
    if not is_search:
        return {"success": False, "error": "AI Max for Search działa tylko na kampaniach Search"}

    current_enabled = current.get("enable_ai_max", False)

    if enable == current_enabled:
        state = "włączony" if current_enabled else "wyłączony"
        return {"success": True, "dry_run": dry_run, "message": f"AI Max już jest {state}",
                "campaign_id": camp["id"], "campaign_name": camp["name"]}

    if dry_run:
        return {"success": True, "dry_run": True, "preview": {
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "current_enable_ai_max": current_enabled,
            "new_enable_ai_max": enable,
        }}

    try:
        c = Campaign()
        c.resource_name = camp["resource_name"]
        c.ai_max_setting.enable_ai_max = enable
        op = MutateOperation(
            campaign_operation=CampaignOperation(
                update=c,
                update_mask=FieldMask(paths=["ai_max_setting.enable_ai_max"]),
            )
        )
        ctx.client.mutate([op], dry_run=False)

        state = "włączony" if enable else "wyłączony"
        return {
            "success": True, "dry_run": False,
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "enable_ai_max": enable,
            "message": f"AI Max {state}",
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany AI Max: {_friendly_error(e)}"}


def update_ad_urls(
    ctx, campaign: str = None, ad_group: str = None,
    final_url: str = None, mobile_final_url: str = None,
    dry_run: bool = True, **kwargs,
) -> dict:
    """Zmień Final URL (i opcjonalnie Mobile Final URL) na reklamach w grupie reklam.

    Zmienia URL na WSZYSTKICH aktywnych reklamach w podanej grupie.
    Jeśli ad_group nie podany — zmienia na wszystkich grupach w kampanii.
    """
    _validate_kwargs("update_ad_urls", kwargs, {
        "campaign_name": "Użyj: campaign=<nazwa lub ID>",
        "campaign_id": "Użyj: campaign=<nazwa lub ID>",
        "ad_group_name": "Użyj: ad_group=<nazwa lub ID>",
        "ad_group_id": "Użyj: ad_group=<nazwa lub ID>",
        "url": "Użyj: final_url=<URL>",
    })
    if campaign is None:
        return {"success": False, "error": "Parametr 'campaign' jest wymagany"}
    if not final_url:
        return {"success": False, "error": "Parametr 'final_url' jest wymagany"}
    if not final_url.startswith("http"):
        return {"success": False, "error": f"final_url musi zaczynać się od http:// lub https://: '{final_url}'"}

    try:
        camp = _resolve_campaign(ctx, campaign)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    cid = _cid(ctx)

    # Pobierz reklamy
    ag_filter = ""
    if ad_group:
        safe_ag = ad_group.replace("'", "\\'")
        if ad_group.strip().isdigit():
            ag_filter = f" AND ad_group.id = {ad_group.strip()}"
        else:
            ag_filter = f" AND ad_group.name = '{safe_ag}'"

    ad_rows = ctx.client.query(
        f"SELECT ad_group_ad.resource_name, ad_group_ad.ad.id, ad_group_ad.ad.final_urls, "
        f"ad_group_ad.ad.type, ad_group_ad.status, "
        f"ad_group.id, ad_group.name "
        f"FROM ad_group_ad "
        f"WHERE campaign.id = {camp['id']}"
        f" AND ad_group_ad.status = 'ENABLED'"
        f"{ag_filter}"
    )

    if not ad_rows:
        msg = f"kampanii '{camp['name']}'"
        if ad_group:
            msg = f"grupie '{ad_group}' w " + msg
        return {"success": False, "error": f"Nie znaleziono aktywnych reklam w {msg}"}

    # Preview
    changes = []
    for row in ad_rows:
        ad_id = str(row.get("ad_id", row.get("id", "")))
        ad_group_ad_rn = row.get("resource_name", "")
        old_urls = row.get("ad_final_urls", row.get("final_urls", []))
        if isinstance(old_urls, str):
            old_urls = [old_urls]
        elif hasattr(old_urls, '__iter__') and not isinstance(old_urls, list):
            old_urls = list(old_urls)
        ag_name = row.get("ad_group_name", "")
        ag_id = str(row.get("ad_group_id", ""))
        changes.append({
            "ad_id": ad_id,
            "ad_group_ad_rn": ad_group_ad_rn,
            "ad_group_name": ag_name,
            "ad_group_id": ag_id,
            "old_url": old_urls[0] if old_urls else "",
            "new_url": final_url,
        })

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "preview": {
                "campaign_id": camp["id"],
                "campaign_name": camp["name"],
                "ads_count": len(changes),
                "changes": changes,
            },
        }

    # Execute — update through AdOperation (final_urls mutable na RSA)
    ops = []
    for ch in changes:
        ad_rn = f"customers/{cid}/ads/{ch['ad_id']}"
        op = MutateOperation()
        ad_op = op.ad_operation
        ad_op.update.resource_name = ad_rn
        ad_op.update.final_urls.append(final_url)
        if mobile_final_url:
            ad_op.update.final_mobile_urls.append(mobile_final_url)

        paths = ["final_urls"]
        if mobile_final_url:
            paths.append("final_mobile_urls")
        ad_op.update_mask.CopyFrom(FieldMask(paths=paths))
        ops.append(op)

    try:
        ctx.client.mutate(ops, dry_run=False)
        return {
            "success": True, "dry_run": False,
            "campaign_id": camp["id"], "campaign_name": camp["name"],
            "ads_updated": len(ops),
            "new_url": final_url,
            "changes": changes,
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd zmiany URL: {_friendly_error(e)}"}


# ═══════════════════════════════════════════════════════════════════
# AD SCHEDULE — harmonogram wyświetlania reklam
# ═══════════════════════════════════════════════════════════════════

_DAY_NAME_TO_ENUM = {
    "MON": DAY_MONDAY, "TUE": DAY_TUESDAY, "WED": DAY_WEDNESDAY,
    "THU": DAY_THURSDAY, "FRI": DAY_FRIDAY, "SAT": DAY_SATURDAY, "SUN": DAY_SUNDAY,
}
_DAY_ENUM_TO_NAME = {
    DAY_MONDAY: "Pon", DAY_TUESDAY: "Wt", DAY_WEDNESDAY: "Śr",
    DAY_THURSDAY: "Czw", DAY_FRIDAY: "Pt", DAY_SATURDAY: "Sob", DAY_SUNDAY: "Nd",
}


def set_ad_schedule(
    ctx,
    campaign: str,
    days: list[str] | None = None,
    start_hour: int = 6,
    end_hour: int = 18,
    dry_run: bool = True,
    **kwargs,
) -> dict:
    """Ustaw harmonogram wyświetlania reklam na kampanii.

    Najpierw usuwa istniejące harmonogramy, potem ustawia nowe.
    Domyślnie: Pon-Pt 6:00-18:00 (bez weekendów).

    Args:
        ctx: BdosContext
        campaign: ID kampanii (str)
        days: lista dni tygodnia, np. ['MON','TUE','WED','THU','FRI'].
              Domyślnie Pon-Pt. Dozwolone: MON, TUE, WED, THU, FRI, SAT, SUN
        start_hour: godzina rozpoczęcia (0-23), domyślnie 6
        end_hour: godzina zakończenia (1-24), domyślnie 18
        dry_run: True = preview, False = wykonaj

    Returns:
        dict z kluczami: success, dry_run, campaign_id, schedule, operations
    """
    _validate_kwargs("set_ad_schedule", kwargs, {
        "campaign_id": "Użyj campaign= (str)",
    })

    if days is None:
        days = ["MON", "TUE", "WED", "THU", "FRI"]

    # Walidacja dni
    invalid = [d for d in days if d.upper() not in _DAY_NAME_TO_ENUM]
    if invalid:
        return {"success": False, "error": f"Nieznane dni: {invalid}. Dozwolone: {list(_DAY_NAME_TO_ENUM.keys())}"}

    # Walidacja godzin
    if not (0 <= start_hour <= 23):
        return {"success": False, "error": f"start_hour musi być 0-23, got {start_hour}"}
    if not (1 <= end_hour <= 24):
        return {"success": False, "error": f"end_hour musi być 1-24, got {end_hour}"}
    if start_hour >= end_hour:
        return {"success": False, "error": f"start_hour ({start_hour}) musi być < end_hour ({end_hour})"}

    cid = ctx.customer_id
    campaign_rn = f"customers/{cid}/campaigns/{campaign}"

    # 1. Pobierz istniejące ad schedules do usunięcia
    existing = ctx.client.query(f"""
        SELECT campaign_criterion.criterion_id,
               campaign_criterion.ad_schedule.day_of_week
        FROM campaign_criterion
        WHERE campaign_criterion.type = 'AD_SCHEDULE'
        AND campaign.id = {campaign}
    """)

    # 2. Buduj operacje REMOVE (istniejące) + CREATE (nowe)
    ops = []

    # Remove existing
    for row in existing:
        criterion_rn = f"customers/{cid}/campaignCriteria/{campaign}~{row['criterion_id']}"
        op = MutateOperation()
        op.campaign_criterion_operation.remove = criterion_rn
        ops.append(op)

    # Create new
    day_enums = [_DAY_NAME_TO_ENUM[d.upper()] for d in days]
    for day_enum in day_enums:
        op = MutateOperation()
        criterion = op.campaign_criterion_operation.create
        criterion.campaign = campaign_rn
        criterion.ad_schedule.day_of_week = day_enum
        criterion.ad_schedule.start_hour = start_hour
        criterion.ad_schedule.start_minute = MINUTE_ZERO
        criterion.ad_schedule.end_hour = end_hour
        criterion.ad_schedule.end_minute = MINUTE_ZERO
        ops.append(op)

    # Opis harmonogramu
    day_names = [_DAY_ENUM_TO_NAME[_DAY_NAME_TO_ENUM[d.upper()]] for d in days]
    schedule_desc = f"{', '.join(day_names)} {start_hour}:00–{end_hour}:00"

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "campaign_id": campaign,
            "schedule": schedule_desc,
            "existing_removed": len(existing),
            "new_schedules": len(day_enums),
            "operations": len(ops),
        }

    try:
        ctx.client.mutate(ops, dry_run=False)
        return {
            "success": True, "dry_run": False,
            "campaign_id": campaign,
            "schedule": schedule_desc,
            "existing_removed": len(existing),
            "new_schedules": len(day_enums),
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd ustawienia harmonogramu: {_friendly_error(e)}"}


def remove_ad_schedule(
    ctx,
    campaign: str,
    dry_run: bool = True,
    **kwargs,
) -> dict:
    """Usuń harmonogram wyświetlania reklam z kampanii (reklamy całą dobę).

    Args:
        ctx: BdosContext
        campaign: ID kampanii (str)
        dry_run: True = preview, False = wykonaj

    Returns:
        dict z kluczami: success, dry_run, campaign_id, removed
    """
    _validate_kwargs("remove_ad_schedule", kwargs, {
        "campaign_id": "Użyj campaign= (str)",
    })

    cid = ctx.customer_id

    existing = ctx.client.query(f"""
        SELECT campaign_criterion.criterion_id,
               campaign_criterion.ad_schedule.day_of_week,
               campaign_criterion.ad_schedule.start_hour,
               campaign_criterion.ad_schedule.end_hour
        FROM campaign_criterion
        WHERE campaign_criterion.type = 'AD_SCHEDULE'
        AND campaign.id = {campaign}
    """)

    if not existing:
        return {
            "success": True, "dry_run": dry_run,
            "campaign_id": campaign,
            "removed": 0,
            "message": "Brak harmonogramu — kampania już wyświetla się całą dobę.",
        }

    ops = []
    for row in existing:
        criterion_rn = f"customers/{cid}/campaignCriteria/{campaign}~{row['criterion_id']}"
        op = MutateOperation()
        op.campaign_criterion_operation.remove = criterion_rn
        ops.append(op)

    schedule_info = []
    for row in existing:
        day = row.get("day_of_week", "?")
        sh = row.get("start_hour", "?")
        eh = row.get("end_hour", "?")
        schedule_info.append(f"{day} {sh}:00–{eh}:00")

    if dry_run:
        return {
            "success": True, "dry_run": True,
            "campaign_id": campaign,
            "to_remove": len(ops),
            "current_schedule": schedule_info,
        }

    try:
        ctx.client.mutate(ops, dry_run=False, allow_remove=True)
        return {
            "success": True, "dry_run": False,
            "campaign_id": campaign,
            "removed": len(ops),
        }
    except GoogleAdsException as e:
        return {"success": False, "error": f"Błąd usuwania harmonogramu: {_friendly_error(e)}"}
