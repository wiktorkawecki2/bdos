"""QueryEngine — buduje GAQL dynamicznie z parametrów."""

import logging
import re
import time
from datetime import datetime, timedelta

from bdos.core.client import AdsClient
from bdos.core.formatter import QueryResult
from bdos.core.store import Store

log = logging.getLogger(__name__)

# Wersja Google Ads API, dla której SCHEMA został zwalidowany.
SCHEMA_API_VERSION = "v23"

_schema_checked = False


def _get_installed_api_version() -> str | None:
    """Zwraca najnowszą wersję API w zainstalowanej bibliotece google-ads."""
    try:
        import google.ads.googleads
        import os
        pkg_dir = os.path.dirname(google.ads.googleads.__file__)
        available = sorted(
            [d for d in os.listdir(pkg_dir) if d.startswith("v")],
            reverse=True,
        )
        return available[0] if available else None
    except Exception:
        return None


def _get_reference_api_version() -> str | None:
    """Zwraca wersję API z field_reference.json (jeśli istnieje)."""
    try:
        import json
        from pathlib import Path
        ref_path = Path(__file__).parent.parent / "data" / "field_reference.json"
        if not ref_path.exists():
            return None
        with open(ref_path, encoding="utf-8") as f:
            data = json.load(f)
        return data.get("_meta", {}).get("api_version")
    except Exception:
        return None


def check_api_version(client: "AdsClient | None" = None):
    """Sprawdza wersję API i automatycznie aktualizuje referencję pól.

    1. Porównuje zainstalowaną wersję google-ads z SCHEMA_API_VERSION
    2. Jeśli field_reference.json nie istnieje lub jest nieaktualny — regeneruje
    3. Waliduje SCHEMA i loguje ostrzeżenia o błędnych polach
    """
    global _schema_checked
    if _schema_checked:
        return
    _schema_checked = True

    installed = _get_installed_api_version()
    if not installed:
        return

    # Ostrzeż jeśli biblioteka nowsza niż SCHEMA
    if installed != SCHEMA_API_VERSION:
        log.warning(
            "Google Ads API ma nowa wersje (%s). BDOS byl testowany "
            "na %s. Jesli cos nie dziala, napisz w Claude: "
            "\"Zaktualizuj BDOS do %s\".",
            installed, SCHEMA_API_VERSION, installed,
        )

    # Sprawdź czy referencja pól jest aktualna
    ref_version = _get_reference_api_version()
    needs_regen = ref_version is None or ref_version != SCHEMA_API_VERSION

    if needs_regen and client is not None:
        _auto_regenerate_reference(client)

    # Waliduj SCHEMA (jeśli referencja istnieje)
    _auto_validate_schema()


def _auto_regenerate_reference(client: "AdsClient"):
    """Automatycznie regeneruje field_reference.json z API."""
    try:
        import json
        from pathlib import Path
        from datetime import datetime

        log.info("Aktualizuje referencje pol Google Ads API...")

        service = client._client.get_service("GoogleAdsFieldService")

        from bdos.tools.generate_field_reference import RESOURCES, _category_name, _data_type_name

        reference = {}
        for resource in RESOURCES:
            query = f"SELECT name, category, data_type, selectable, filterable, sortable, selectable_with WHERE name LIKE '{resource}.%'"
            try:
                response = service.search_google_ads_fields(query=query)
                fields = {}
                for field in response:
                    fields[field.name] = {
                        "category": _category_name(field.category),
                        "data_type": _data_type_name(field.data_type),
                        "selectable": field.selectable,
                        "filterable": field.filterable,
                        "sortable": field.sortable,
                        "selectable_with": list(field.selectable_with),
                    }
                reference[resource] = fields
            except Exception:
                continue

        if not reference:
            return

        output = {
            "_meta": {
                "api_version": SCHEMA_API_VERSION,
                "generated": datetime.now().isoformat(),
                "total_fields": sum(len(v) for v in reference.values()),
                "resources": len(reference),
            },
            **reference,
        }

        output_path = Path(__file__).parent.parent / "data" / "field_reference.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

        log.info(
            "Referencja pol zaktualizowana: %d pol z %d resources (API %s)",
            output["_meta"]["total_fields"], output["_meta"]["resources"],
            SCHEMA_API_VERSION,
        )
    except Exception as e:
        log.debug("Nie udalo sie zaktualizowac referencji pol: %s", e)


def _auto_validate_schema():
    """Waliduje SCHEMA i loguje ostrzeżenia o błędnych polach."""
    try:
        from bdos.tools.schema_validator import validate_schema, REFERENCE_PATH
        if not REFERENCE_PATH.exists():
            return
        errors = validate_schema()
        for error in errors:
            log.warning("SCHEMA: %s", error)
    except Exception:
        pass


# Schemat: encja → (resource, pola, metryki, segmenty)
SCHEMA: dict[str, dict] = {
    "campaigns": {
        "resource": "campaign",
        "fields": {
            "id": "campaign.id",
            "name": "campaign.name",
            "status": "campaign.status",
            "type": "campaign.advertising_channel_type",
            "bid_strategy": "campaign.bidding_strategy_type",
            "budget": "campaign_budget.amount_micros",
            "target_cpa": "campaign.maximize_conversions.target_cpa_micros",
            "target_roas": "campaign.maximize_conversion_value.target_roas",
            "portfolio_strategy": "campaign.bidding_strategy",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            "conversions": "metrics.conversions_by_conversion_date",
            "conv_value": "metrics.conversions_value_by_conversion_date",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
                        "search_impr_share": "metrics.search_impression_share",
            "search_lost_is_budget": "metrics.search_budget_lost_impression_share",
            "search_lost_is_rank": "metrics.search_rank_lost_impression_share",
        },
        "segments": ["date", "device", "ad_network_type"],
        "cache_ttl": 1,
    },
    "adgroups": {
        "resource": "ad_group",
        "fields": {
            "name": "ad_group.name",
            "status": "ad_group.status",
            "campaign": "campaign.name",
            "type": "ad_group.type",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            "conversions": "metrics.conversions_by_conversion_date",
            "conv_value": "metrics.conversions_value_by_conversion_date",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
                    },
        "segments": ["date", "device"],
        "cache_ttl": 4,
    },
    "keywords": {
        "resource": "keyword_view",
        "fields": {
            "keyword": "ad_group_criterion.keyword.text",
            "match_type": "ad_group_criterion.keyword.match_type",
            "quality_score": "ad_group_criterion.quality_info.quality_score",
            "status": "ad_group_criterion.status",
            "campaign": "campaign.name",
            "adgroup": "ad_group.name",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            "conversions": "metrics.conversions_by_conversion_date",
            "conv_value": "metrics.conversions_value_by_conversion_date",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
                    },
        "segments": ["date", "device"],
        "cache_ttl": 4,
    },
    "search_terms": {
        "resource": "search_term_view",
        "fields": {
            "term": "search_term_view.search_term",
            "campaign": "campaign.name",
            "adgroup": "ad_group.name",
            "status": "search_term_view.status",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            # search_term_view NIE wspiera _by_conversion_date
            "conversions": "metrics.conversions",
            "conv_value": "metrics.conversions_value",
        },
        "segments": ["date"],
    },
    "ads": {
        "resource": "ad_group_ad",
        "fields": {
            "ad_id": "ad_group_ad.ad.id",
            "ad_type": "ad_group_ad.ad.type",
            "status": "ad_group_ad.status",
            "strength": "ad_group_ad.ad_strength",
            "campaign": "campaign.name",
            "adgroup": "ad_group.name",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            "conversions": "metrics.conversions_by_conversion_date",
            "conv_value": "metrics.conversions_value_by_conversion_date",
            "ctr": "metrics.ctr",
        },
        "segments": ["date"],
        "cache_ttl": 4,
    },
    "ad_texts": {
        "resource": "ad_group_ad",
        "fields": {
            "campaign": "campaign.name",
            "campaign_status": "campaign.status",
            "campaign_type": "campaign.advertising_channel_type",
            "adgroup": "ad_group.name",
            "ad_id": "ad_group_ad.ad.id",
            "ad_type": "ad_group_ad.ad.type",
            "status": "ad_group_ad.status",
            "strength": "ad_group_ad.ad_strength",
            "headlines": "ad_group_ad.ad.responsive_search_ad.headlines",
            "descriptions": "ad_group_ad.ad.responsive_search_ad.descriptions",
            "final_urls": "ad_group_ad.ad.final_urls",
        },
        "metrics": {},
        "segments": [],
        "no_date_range": True,
        "cache_ttl": 1,
    },
    "pmax_assets": {
        "resource": "asset_group_asset",
        "fields": {
            "campaign": "campaign.name",
            "campaign_status": "campaign.status",
            "asset_group": "asset_group.name",
            "field_type": "asset_group_asset.field_type",
            "status": "asset_group_asset.status",
            "text": "asset.text_asset.text",
            "asset_name": "asset.name",
        },
        "metrics": {},
        "segments": [],
        "no_date_range": True,
        "base_filters": [
            "campaign.advertising_channel_type = 'PERFORMANCE_MAX'",
        ],
        "cache_ttl": 1,
    },
    "pmax_search_terms": {
        "resource": "campaign_search_term_view",
        "fields": {
            "term": "campaign_search_term_view.search_term",
            "campaign": "campaign.name",
            "campaign_type": "campaign.advertising_channel_type",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            # campaign_search_term_view NIE wspiera _by_conversion_date
            "conversions": "metrics.conversions",
            "conv_value": "metrics.conversions_value",
        },
        "segments": ["date"],
    },
    "shopping_performance": {
        "resource": "shopping_performance_view",
        "fields": {
            "campaign": "campaign.name",
            "product_type_l1": "segments.product_type_l1",
            "product_type_l2": "segments.product_type_l2",
            "product_type_l3": "segments.product_type_l3",
            "product_type_l4": "segments.product_type_l4",
            "product_type_l5": "segments.product_type_l5",
            "product_item_id": "segments.product_item_id",
            "product_title": "segments.product_title",
            "product_brand": "segments.product_brand",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            "conversions": "metrics.conversions_by_conversion_date",
            "conv_value": "metrics.conversions_value_by_conversion_date",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
        },
        "segments": ["date", "device"],
        "cache_ttl": 4,
    },
    "geo_performance": {
        "resource": "geographic_view",
        "fields": {
            "campaign": "campaign.name",
            "campaign_type": "campaign.advertising_channel_type",
            "campaign_status": "campaign.status",
            "country_id": "geographic_view.country_criterion_id",
            "location_type": "geographic_view.location_type",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            # geographic_view NIE wspiera _by_conversion_date
            "conversions": "metrics.conversions",
            "conv_value": "metrics.conversions_value",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
        },
        "segments": ["date"],
    },
    "user_locations": {
        "resource": "user_location_view",
        "fields": {
            "campaign": "campaign.name",
            "campaign_type": "campaign.advertising_channel_type",
            "campaign_status": "campaign.status",
            "country_id": "user_location_view.country_criterion_id",
            "targeting_location": "user_location_view.targeting_location",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            # user_location_view NIE wspiera _by_conversion_date
            "conversions": "metrics.conversions",
            "conv_value": "metrics.conversions_value",
        },
        "segments": ["date"],
    },
    "location_targeting": {
        "resource": "campaign_criterion",
        "fields": {
            "campaign": "campaign.name",
            "campaign_type": "campaign.advertising_channel_type",
            "geo_target": "campaign_criterion.location.geo_target_constant",
            "bid_modifier": "campaign_criterion.bid_modifier",
            "negative": "campaign_criterion.negative",
        },
        "metrics": {},
        "segments": [],
        "no_date_range": True,
        "base_filters": ["campaign_criterion.type = 'LOCATION'"],
        "cache_ttl": 1,
    },
    "proximity": {
        "resource": "campaign_criterion",
        "fields": {
            "campaign": "campaign.name",
            "campaign_type": "campaign.advertising_channel_type",
            "city": "campaign_criterion.proximity.address.city_name",
            "postal_code": "campaign_criterion.proximity.address.postal_code",
            "radius": "campaign_criterion.proximity.radius",
            "radius_units": "campaign_criterion.proximity.radius_units",
            "negative": "campaign_criterion.negative",
        },
        "metrics": {},
        "segments": [],
        "no_date_range": True,
        "base_filters": ["campaign_criterion.type = 'PROXIMITY'"],
        "cache_ttl": 1,
    },
    "geo_settings": {
        "resource": "campaign",
        "fields": {
            "name": "campaign.name",
            "status": "campaign.status",
            "type": "campaign.advertising_channel_type",
            "positive_geo_type": "campaign.geo_target_type_setting.positive_geo_target_type",
            "negative_geo_type": "campaign.geo_target_type_setting.negative_geo_target_type",
        },
        "metrics": {},
        "segments": [],
        "no_date_range": True,
        "cache_ttl": 1,
    },
    "change_history": {
        "resource": "change_event",
        "fields": {
            "campaign": "campaign.name",
            "change_time": "change_event.change_date_time",
            "resource_type": "change_event.change_resource_type",
            "operation": "change_event.resource_change_operation",
            "resource_name": "change_event.resource_name",
            "changed_resource": "change_event.change_resource_name",
            "changed_fields": "change_event.changed_fields",
            "new_resource": "change_event.new_resource",
            "old_resource": "change_event.old_resource",
            "user_email": "change_event.user_email",
            "client_type": "change_event.client_type",
        },
        "metrics": {},
        "segments": [],
        "no_date_range": True,
        "cache_ttl": 0,
    },
}

# Pola metryczne w micros — do konwersji filtrów
MICROS_METRIC_KEYS = {"cost", "avg_cpc", "cpa", "budget", "target_cpa"}

# Cel biddingowy żyje w różnych polach API per typ kampanii:
#   PMax/Search:  ROAS → maximize_conversion_value.target_roas    | CPA → maximize_conversions.target_cpa_micros
#   Shopping:     ROAS → campaign.target_roas.target_roas (standalone!) | CPA → nie obsługuje
#   Display:      ROAS → maximize_conversion_value.target_roas    | CPA → campaign.target_cpa.target_cpa_micros (standalone!)
# build() automatycznie dodaje oba warianty do SELECT, field_map mapuje je na ten sam klucz.
# _convert_row w client.py zachowuje niezerową wartość — więc odczyt działa niezależnie od typu kampanii.
BIDDING_ALT_FIELDS = {
    "campaign.maximize_conversion_value.target_roas": "campaign.target_roas.target_roas",
    "campaign.maximize_conversions.target_cpa_micros": "campaign.target_cpa.target_cpa_micros",
}

# Pola enumowe — wartości konwertowane na uppercase z cudzysłowami w GAQL
ENUM_FIELDS = {
    "status", "type", "bid_strategy", "match_type", "campaign_status",
    "campaign_type", "location_type", "positive_geo_type", "negative_geo_type",
    "ad_type", "strength",
    "resource_type", "operation", "client_type",
}


class QueryEngine:
    # Derived metrics — obliczane w Pythonie, NIE dostępne w GAQL filtrach
    _DERIVED_METRICS = {"roas", "conv_rate", "cpc", "cpa"}

    # Znane błędne nazwy parametrów → poprawna nazwa + przykład
    _PARAM_TYPOS = {
        "order_by": ("sort", "sort='-cost'"),
        "orderby": ("sort", "sort='-cost'"),
        "order": ("sort", "sort='-cost'"),
        "sorting": ("sort", "sort='-cost'"),
        "filter": ("filters", "filters=[\"status = 'ENABLED'\"]"),
        "where": ("filters", "filters=[\"status = 'ENABLED'\"]"),
        "segment": ("segment_by", "segment_by='date'"),
        "segments": ("segment_by", "segment_by='date'"),
        "max_rows": ("limit", "limit=50"),
        "no_cache": ("no_cache", "no_cache=True"),
    }

    def __init__(self, client: AdsClient, store: Store | None = None):
        self.client = client
        self.store = store
        check_api_version(client=client)

    # ── Walidacja parametrów execute() ────────────────────────────

    def _validate_execute_args(self, entity: str, filters, kwargs):
        """Waliduj parametry execute() — TypeError/ValueError zamiast błędów API.

        Każdy błąd zwraca dokładną instrukcję naprawy.
        """
        # 1. Nieznane parametry (order_by, filter, where, ...)
        for key, (correct, example) in self._PARAM_TYPOS.items():
            if key in kwargs:
                raise TypeError(
                    f"Nieznany parametr '{key}'. "
                    f"Użyj: {example}"
                )
        if kwargs:
            unknown = ", ".join(kwargs.keys())
            raise TypeError(
                f"Nieznane parametry: {unknown}.\n"
                f"Dozwolone: entity, fields, metrics, filters, segment_by, "
                f"sort, limit, days, date_from, date_to, no_cache"
            )

        # 2. Encja musi istnieć w SCHEMA
        if entity not in SCHEMA:
            available = ", ".join(sorted(SCHEMA.keys()))
            raise ValueError(
                f"Encja '{entity}' nie istnieje w SCHEMA.\n"
                f"Dostępne: {available}"
            )

        # 3. filters musi być list[str], nie dict
        if filters is not None and not isinstance(filters, list):
            raise TypeError(
                f"filters musi być list[str], nie {type(filters).__name__}.\n"
                f"Poprawnie: filters=[\"status = 'ENABLED'\", \"cost > 0\"]\n"
                f"Źle:       filters={{'status': 'ENABLED'}} ← to dict!"
            )

        if not filters:
            return

        # 4. Każdy filtr musi być stringiem
        for i, f in enumerate(filters):
            if not isinstance(f, str):
                raise TypeError(
                    f"filters[{i}] musi być str, nie {type(f).__name__}.\n"
                    f"Poprawnie: \"status = 'ENABLED'\"\n"
                    f"Źle:       {f!r}"
                )

        # 5. Prefiksy GAQL w filtrach (campaign.status, ad_group.name, metrics.cost_micros)
        for f in filters:
            lhs = re.split(r'[><=!]| IN | NOT | BETWEEN ', f, maxsplit=1)[0].strip()
            if '.' in lhs:
                raise ValueError(
                    f"Filtr '{f}' zawiera prefix z kropką — użyj krótkiego klucza.\n"
                    f"Engine sam dodaje prefix (campaign., ad_group., metrics.).\n"
                    f"NIE: campaign.status = 'ENABLED'  → wyjdzie campaign.campaign.status\n"
                    f"TAK: status = 'ENABLED'"
                )

        # 6. Derived metrics w filtrach (roas, conv_rate, cpc, cpa)
        schema = SCHEMA.get(entity, {})
        all_fields = {**schema.get("fields", {}), **schema.get("metrics", {})}
        for f in filters:
            lhs = re.split(r'[><=!]| IN | NOT | BETWEEN | LIKE ', f, maxsplit=1)[0].strip()
            if lhs in self._DERIVED_METRICS and lhs not in all_fields:
                raise ValueError(
                    f"'{lhs}' to derived metric — NIE działa w filtrach GAQL.\n"
                    f"Filtruj w Pythonie po pobraniu danych:\n"
                    f"  [r for r in result.data if r.get('{lhs}', 0) > 500]"
                )

        # 7. Klucz filtru musi istnieć w SCHEMA encji
        for f in filters:
            lhs = re.split(r'[><=!]| IN | NOT | BETWEEN | LIKE ', f, maxsplit=1)[0].strip()
            if lhs and lhs not in all_fields and lhs not in self._DERIVED_METRICS:
                available = ", ".join(sorted(all_fields.keys()))
                raise ValueError(
                    f"Klucz '{lhs}' nie istnieje w SCHEMA encji '{entity}'.\n"
                    f"Dostępne klucze: {available}\n"
                    f"Jeśli szukasz po nazwie kampanii w innej encji — "
                    f"pobierz dane i filtruj w Pythonie."
                )

    def build(self,
              entity: str,
              fields: list[str] | None = None,
              metrics: list[str] | None = None,
              filters: list[str] | None = None,
              segment_by: str | None = None,
              sort: str | None = None,
              limit: int | None = None,
              days: int = 30,
              date_from: str | None = None,
              date_to: str | None = None,
              ) -> str:
        """Zbuduj GAQL z parametrów."""
        if entity not in SCHEMA:
            raise ValueError(f"Nieznana encja: {entity}. Dostępne: {', '.join(SCHEMA.keys())}")

        schema = SCHEMA[entity]
        resource = schema["resource"]

        # SELECT
        select_parts = []

        # Pola
        available_fields = schema["fields"]
        chosen_fields = fields or list(available_fields.keys())
        for f in chosen_fields:
            if f in available_fields:
                select_parts.append(available_fields[f])

        # Metryki — domyślnie WSZYSTKIE ze SCHEMA
        # metrics=None → wszystkie, metrics=[] → BEZ metryk (listing mode)
        available_metrics = schema.get("metrics", {})
        chosen_metrics = list(available_metrics.keys()) if metrics is None else metrics
        for m in chosen_metrics:
            if m in available_metrics:
                select_parts.append(available_metrics[m])

        # Drugie pole API dla target_roas/target_cpa (różne per typ kampanii)
        for primary, alt in BIDDING_ALT_FIELDS.items():
            if primary in select_parts and alt not in select_parts:
                select_parts.append(alt)

        # Segment
        if segment_by and segment_by in schema.get("segments", []):
            select_parts.append(f"segments.{segment_by}")

        # Auto-dodaj segments.date gdy metryki _by_conversion_date są w SELECT
        has_conv_date_metric = any("by_conversion_date" in p for p in select_parts)
        has_segments_date = "segments.date" in select_parts
        if has_conv_date_metric and not has_segments_date:
            select_parts.append("segments.date")

        # FROM
        from_clause = resource

        # WHERE
        where_parts = []

        # Base filters z SCHEMA (np. campaign_criterion.type = 'LOCATION')
        for bf in schema.get("base_filters", []):
            where_parts.append(bf)

        # Date range (pomijaj dla encji statycznych bez metryk)
        if not schema.get("no_date_range"):
            if date_from and date_to:
                where_parts.append(f'segments.date BETWEEN "{date_from}" AND "{date_to}"')
            elif days:
                if days == 7:
                    where_parts.append("segments.date DURING LAST_7_DAYS")
                elif days == 14:
                    where_parts.append("segments.date DURING LAST_14_DAYS")
                elif days == 30:
                    where_parts.append("segments.date DURING LAST_30_DAYS")
                else:
                    end = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
                    start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
                    where_parts.append(f'segments.date BETWEEN "{start}" AND "{end}"')

        # change_history: automatyczny zakres dat (format YYYYMMDD)
        # Google Ads API limit: max 29 dni wstecz dla change_event
        elif entity == "change_history":
            if date_from and date_to:
                cf = date_from.replace("-", "")
                ct = date_to.replace("-", "")
            else:
                days = min(days, 29)
                ct = datetime.now().strftime("%Y%m%d")
                cf = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")
            where_parts.append(
                f"change_event.change_date_time >= '{cf}' "
                f"AND change_event.change_date_time <= '{ct}'"
            )

        # Custom filters
        if filters:
            for f in filters:
                gaql_filter = self._translate_filter(f, entity)
                where_parts.append(gaql_filter)

            # Auto-dodaj pola z filtrów do SELECT (GAQL wymaga tego)
            self._ensure_filter_fields_in_select(filters, entity, select_parts)

        # SELECT clause (po filtrach — żeby uwzględnić pola dodane z WHERE)
        select_clause = ",\n  ".join(select_parts)

        where_clause = ""
        if where_parts:
            where_clause = "\nWHERE " + "\n  AND ".join(where_parts)

        # ORDER BY
        order_clause = ""
        if sort:
            gaql_sort = self._translate_sort(sort, entity)
            if gaql_sort:
                order_clause = f"\nORDER BY {gaql_sort}"

        # LIMIT
        limit_clause = ""
        if limit:
            limit_clause = f"\nLIMIT {limit}"

        gaql = f"SELECT\n  {select_clause}\nFROM {from_clause}{where_clause}{order_clause}{limit_clause}"
        return gaql

    def execute(self,
                entity: str,
                fields: list[str] | None = None,
                metrics: list[str] | None = None,
                filters: list[str] | None = None,
                segment_by: str | None = None,
                sort: str | None = None,
                limit: int | None = None,
                days: int = 30,
                date_from: str | None = None,
                date_to: str | None = None,
                no_cache: bool = False,
                **kwargs,
                ) -> QueryResult:
        """build + query + cache.

        Automatycznie agreguje wiersze dzienne gdy segments.date został
        dodany wyłącznie dla _by_conversion_date (użytkownik nie prosił
        o segment_by='date'). Dzięki temu engine zwraca 1 wiersz per
        encja zamiast N wierszy per dzień.
        """
        # ── Walidacja parametrów ─────────────────────────────────
        self._validate_execute_args(entity, filters, kwargs)

        # Wykryj czy agregacja będzie potrzebna
        # (_by_conversion_date wymusza segments.date → wiersze per dzień)
        schema = SCHEMA[entity]
        chosen = list(schema.get("metrics", {}).keys()) if metrics is None else metrics
        avail = schema.get("metrics", {})
        has_conv_date = any(
            "by_conversion_date" in avail.get(m, "")
            for m in chosen if m in avail
        )
        need_aggregate = has_conv_date and segment_by != "date"

        # Gdy agregujemy, buduj bez LIMIT — limit zastosujemy po agregacji
        build_limit = None if need_aggregate else limit

        gaql = self.build(entity, fields, metrics, filters, segment_by,
                          sort, build_limit, days, date_from, date_to)

        cache_ttl = schema.get("cache_ttl", 24)
        use_cache = self.store and not no_cache and cache_ttl > 0

        # Date range dla cache
        if date_from and date_to:
            dr = (date_from, date_to)
        else:
            end = datetime.now().strftime("%Y-%m-%d")
            start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            dr = (start, end)

        # Cache check
        if use_cache:
            cached = self.store.cache_get(self.client.account.id, gaql, dr[0], dr[1])
            if cached:
                created = datetime.fromisoformat(cached.created_at)
                age_min = int((datetime.now() - created).total_seconds() / 60)
                data = cached.data
                if need_aggregate:
                    data = self._aggregate_daily_rows(data, entity)
                data = self._add_derived(data)
                if need_aggregate:
                    data = self._post_aggregate_sort_limit(data, sort, entity, limit)
                return QueryResult(
                    data=data, gaql=gaql, row_count=len(data),
                    from_cache=True, execution_ms=0,
                    account_id=self.client.account.id, date_range=dr,
                    cache_age_minutes=age_min,
                )

        # Execute — z mapowaniem pól SCHEMA
        field_map = self._build_field_map(entity)
        t0 = time.time()
        data = self.client.query(gaql, field_map=field_map)
        execution_ms = int((time.time() - t0) * 1000)

        # Cache put (surowe dane dzienne, agregacja przy odczycie)
        if use_cache:
            self.store.cache_put(self.client.account.id, gaql, dr[0], dr[1], data,
                                 ttl_hours=cache_ttl)

        # Agreguj wiersze dzienne → 1 wiersz per encja
        if need_aggregate:
            data = self._aggregate_daily_rows(data, entity)

        # Calculate derived metrics
        data = self._add_derived(data)

        # Sort i limit po agregacji (GAQL LIMIT był pominięty)
        if need_aggregate:
            data = self._post_aggregate_sort_limit(data, sort, entity, limit)

        return QueryResult(
            data=data, gaql=gaql, row_count=len(data),
            from_cache=False, execution_ms=execution_ms,
            account_id=self.client.account.id, date_range=dr
        )

    def _ensure_filter_fields_in_select(
        self, filters: list[str], entity: str, select_parts: list[str],
    ):
        """Dodaje do SELECT pola referencjonowane w filtrach.

        GAQL wymaga żeby każde pole w WHERE było też w SELECT.
        Bez tego GaqlValidator rzuca WHERE_NOT_IN_SELECT.
        """
        schema = SCHEMA[entity]
        all_fields = {**schema["fields"], **schema.get("metrics", {})}

        for user_filter in filters:
            for key in sorted(all_fields.keys(), key=len, reverse=True):
                if re.search(rf'\b{re.escape(key)}\b', user_filter):
                    gaql_name = all_fields[key]
                    if gaql_name not in select_parts:
                        select_parts.append(gaql_name)

    def _translate_filter(self, user_filter: str, entity: str) -> str:
        """Tłumaczy filtr użytkownika na GAQL.

        Używa placeholderów, żeby zamiana 'campaign_type' → 'campaign.advertising_channel_type'
        nie powodowała ponownej zamiany 'campaign' → 'campaign.name'.
        """
        schema = SCHEMA[entity]
        all_fields = {**schema["fields"], **schema.get("metrics", {})}

        result = user_filter
        placeholders = {}

        # Sortuj klucze najdłuższe-najpierw
        for i, key in enumerate(sorted(all_fields.keys(), key=len, reverse=True)):
            gaql_name = all_fields[key]
            if not re.search(rf'\b{re.escape(key)}\b', result):
                continue

            placeholder = f"__FIELD_{i}__"

            # Konwertuj wartość jeśli pole w micros
            if key in MICROS_METRIC_KEYS:
                # BETWEEN: cost BETWEEN 100 AND 500
                between_pattern = rf'\b{re.escape(key)}\s+BETWEEN\s+(\d+\.?\d*)\s+AND\s+(\d+\.?\d*)'
                between_match = re.search(between_pattern, result, re.IGNORECASE)
                if between_match:
                    lo = int(float(between_match.group(1)) * 1_000_000)
                    hi = int(float(between_match.group(2)) * 1_000_000)
                    placeholders[placeholder] = f"{gaql_name} BETWEEN {lo} AND {hi}"
                    result = result.replace(between_match.group(0), placeholder)
                    continue

                # Standardowe operatory: cost > 100
                pattern = rf'\b{re.escape(key)}\s*([><=!]+)\s*(\d+\.?\d*)'
                match = re.search(pattern, result)
                if match:
                    op = match.group(1)
                    val = float(match.group(2)) * 1_000_000
                    placeholders[placeholder] = f"{gaql_name} {op} {int(val)}"
                    result = result.replace(match.group(0), placeholder)
                    continue

            # Konwertuj wartości enumów na GAQL format (uppercase + cudzysłowy)
            if key in ENUM_FIELDS:
                # IN/NOT IN z listą w nawiasach: status IN (enabled, paused)
                in_pattern = rf'\b{re.escape(key)}\s*(NOT\s+IN|IN)\s*\(([^)]+)\)'
                in_match = re.search(in_pattern, result, re.IGNORECASE)
                if in_match:
                    op = in_match.group(1).upper()
                    raw_vals = in_match.group(2)
                    converted = ", ".join(
                        f"'{self._sanitize_enum(v.strip())}'" for v in raw_vals.split(",")
                    )
                    placeholders[placeholder] = f"{gaql_name} {op} ({converted})"
                    result = result.replace(in_match.group(0), placeholder)
                    continue

                # Pojedyncza wartość: status = enabled
                pattern = rf'\b{re.escape(key)}\s*([><=!]+|!=)\s*(\w+)'
                match = re.search(pattern, result, re.IGNORECASE)
                if match:
                    op = match.group(1)
                    val = self._sanitize_enum(match.group(2))
                    if not val.startswith("'"):
                        val = f"'{val}'"
                    placeholders[placeholder] = f"{gaql_name} {op} {val}"
                    result = result.replace(match.group(0), placeholder)
                    continue

            placeholders[placeholder] = gaql_name
            result = re.sub(rf'\b{re.escape(key)}\b', placeholder, result)

        # Zamień placeholdery na docelowe wartości GAQL
        for placeholder, value in placeholders.items():
            result = result.replace(placeholder, value)

        return result

    @staticmethod
    def _sanitize_enum(value: str) -> str:
        """Oczyść wartość enuma — tylko litery, cyfry i podkreślniki."""
        return re.sub(r'[^A-Za-z0-9_]', '', value).upper()

    def _translate_sort(self, sort: str, entity: str) -> str:
        """Tłumaczy sort użytkownika na GAQL ORDER BY."""
        schema = SCHEMA[entity]
        all_fields = {**schema["fields"], **schema.get("metrics", {})}

        # Format ze spacją: "cost desc" lub "conversions asc"
        space_parts = sort.rsplit(" ", 1)
        if len(space_parts) == 2 and space_parts[1].lower() in ("asc", "desc"):
            key, direction = space_parts
            if key in all_fields:
                return f"{all_fields[key]} {direction.upper()}"

        # Format z podkreślnikiem: "cost_desc" lub "conversions_asc"
        parts = sort.rsplit("_", 1)
        if len(parts) == 2 and parts[1] in ("asc", "desc"):
            key, direction = parts
            if key in all_fields:
                return f"{all_fields[key]} {direction.upper()}"

        # Fallback: spróbuj bezpośrednio
        if sort in all_fields:
            return f"{all_fields[sort]} DESC"

        return ""

    def _add_derived(self, data: list[dict]) -> list[dict]:
        """Dodaje wyliczane metryki: ROAS, CPA, CPC, CR, budget utilization.

        Zasada: kod liczy, Claude interpretuje. Wszystkie derived metrics
        są pre-kalkulowane tutaj — Claude nigdy nie liczy ręcznie.
        """
        for row in data:
            cost = row.get("cost") or 0
            clicks = row.get("clicks") or 0
            impressions = row.get("impressions") or 0
            conv = row.get("conversions") or 0
            conv_value = row.get("conv_value") or 0
            budget = row.get("budget") or 0

            # ROAS (jako procent: 551% = wartość konwersji 5.51x kosztu)
            if cost > 0 and conv_value > 0:
                row["roas"] = int(round((conv_value / cost) * 100))

            # CPA
            if "cpa" not in row and cost > 0 and conv > 0:
                row["cpa"] = round(cost / conv, 2)

            # CPC (cost per click)
            if "cpc" not in row and cost > 0 and clicks > 0:
                row["cpc"] = round(cost / clicks, 2)

            # Conv.Rate (%) — wartość JUŻ jest procentem (5.0 = 5.0%)
            # Formatuj :.2f%, NIE :.2% (:.2% mnoży ×100 ponownie)
            if "conv_rate" not in row and clicks > 0 and conv > 0:
                row["conv_rate"] = round((conv / clicks) * 100, 2)

            # Budget utilization %
            if budget > 0 and cost > 0:
                row["budget_util_pct"] = round((cost / budget) * 100, 1)

        return data

    def changes_by_label(self, label_name: str, days: int = 30,
                         limit: int = 500) -> list[dict]:
        """Pobierz historię zmian dla reklam z daną etykietą.

        Krok 1: Pobiera ID reklam z etykietą (ad_group_ad_label).
        Krok 2: Pobiera change_event i filtruje po tych ID.
        """
        # Krok 1: reklamy z etykietą
        safe_label = label_name.replace("'", "\\'")
        labeled = self.client.query(
            f'SELECT ad_group_ad.ad.id, campaign.name, ad_group.name, label.name '
            f'FROM ad_group_ad_label '
            f"WHERE label.name = '{safe_label}' "
            f'LIMIT 1000'
        )
        if not labeled:
            return []

        ad_ids = {str(row["ad_id"]) for row in labeled}

        # Krok 2: change_event z okresu
        end = (datetime.now() + timedelta(days=1)).strftime("%Y%m%d")
        start = (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")

        changes = self.client.query(
            f'SELECT '
            f'  campaign.name, '
            f'  change_event.change_date_time, '
            f'  change_event.change_resource_name, '
            f'  change_event.change_resource_type, '
            f'  change_event.resource_change_operation, '
            f'  change_event.changed_fields, '
            f'  change_event.client_type, '
            f'  change_event.user_email '
            f'FROM change_event '
            f"WHERE change_event.change_date_time >= '{start}' "
            f"  AND change_event.change_date_time <= '{end}' "
            f'ORDER BY change_event.change_date_time DESC '
            f'LIMIT {limit}'
        )

        # Krok 3: filtruj — AD ID z change_resource_name
        results = []
        for row in changes:
            crn = str(row.get("change_resource_name", ""))
            ad_id = crn.rsplit("/", 1)[-1] if "/ads/" in crn else None
            if ad_id and ad_id in ad_ids:
                row["ad_id"] = int(ad_id)
                results.append(row)

        return results

    # ------------------------------------------------------------------
    # Agregacja wierszy dziennych
    # ------------------------------------------------------------------

    def _aggregate_daily_rows(self, data: list[dict], entity: str) -> list[dict]:
        """Agreguj wiersze dzienne → 1 wiersz per encja.

        Wywoływane gdy segments.date został auto-dodany dla
        _by_conversion_date, a użytkownik NIE prosił o segment_by='date'.

        - Metryki addytywne (impressions, clicks, cost, conv, conv_value): SUM
        - Metryki rate (ctr, avg_cpc): recalculate z sum
        - IS metryki (search_impr_share, lost_budget, lost_rank):
          impression-weighted average (najlepsza aproksymacja)
        - Pole 'date': usuwane z wyniku
        """
        if not data:
            return data

        schema = SCHEMA[entity]
        schema_metric_keys = set(schema.get("metrics", {}).keys())
        derived_keys = {"roas", "cpa", "cpc", "conv_rate", "budget_util_pct"}

        # Metryki do sumowania
        sum_keys = {"impressions", "clicks", "cost", "conversions", "conv_value"}

        # Metryki IS — weighted average by impressions
        is_keys = {"search_impr_share", "search_lost_is_budget", "search_lost_is_rank"}

        # Pola niestabilne — mogą się zmieniać w trakcie okresu, nie identyfikują encji
        unstable_keys = {
            "budget", "target_cpa", "target_roas",
            "bid_strategy", "portfolio_strategy", "quality_score", "strength",
        }

        # Klucze grupowania = wszystko co NIE jest metryką, datą, derived, ani niestabilne
        skip = schema_metric_keys | derived_keys | {"date"} | unstable_keys
        sample_keys = list(data[0].keys())
        group_key_names = [k for k in sample_keys if k not in skip]

        groups: dict[tuple, dict] = {}
        for row in data:
            key = tuple(row.get(k) for k in group_key_names)
            if key not in groups:
                groups[key] = {
                    **{k: row.get(k) for k in group_key_names},
                    **{m: 0 for m in sum_keys if m in row},
                    "_is_num": {m: 0.0 for m in is_keys},
                    "_is_den": {m: 0.0 for m in is_keys},
                    "_latest_date": row.get("date", ""),
                    "_unstable": {k: row.get(k) for k in unstable_keys if k in row},
                }

            g = groups[key]
            impr = row.get("impressions") or 0

            for m in sum_keys:
                if m in row:
                    g[m] += (row.get(m) or 0)

            for m in is_keys:
                val = row.get(m)
                if val is not None and val > 0 and impr > 0:
                    g["_is_num"][m] += val * impr
                    g["_is_den"][m] += impr

            # Niestabilne pola — bierz z najnowszego dnia
            row_date = row.get("date", "")
            if row_date >= g["_latest_date"]:
                g["_latest_date"] = row_date
                for k in unstable_keys:
                    if k in row and row[k] is not None:
                        g["_unstable"][k] = row[k]

        result = []
        for g in groups.values():
            row = {k: v for k, v in g.items()
                   if not k.startswith("_")}

            # Niestabilne pola — wstaw ostatnią (najnowszą) wartość
            for k, v in g.get("_unstable", {}).items():
                if v is not None:
                    row[k] = v

            # IS metrics — weighted average
            for m in is_keys:
                den = g["_is_den"][m]
                if den > 0:
                    row[m] = g["_is_num"][m] / den

            # CTR i avg_cpc — recalculate z sum
            impr = row.get("impressions") or 0
            clicks = row.get("clicks") or 0
            cost = row.get("cost") or 0
            if impr > 0 and clicks > 0:
                row["ctr"] = round((clicks / impr) * 100, 2)
            if clicks > 0 and cost > 0:
                row["avg_cpc"] = round(cost / clicks, 2)

            result.append(row)

        return result

    def _post_aggregate_sort_limit(
        self, data: list[dict], sort: str | None,
        entity: str, limit: int | None,
    ) -> list[dict]:
        """Sort i limit po agregacji + _add_derived."""
        if sort:
            sort_key, sort_dir = self._parse_sort_params(sort)
            if sort_key:
                data.sort(
                    key=lambda x: x.get(sort_key, 0) or 0,
                    reverse=(sort_dir == "DESC"),
                )
        if limit:
            data = data[:limit]
        return data

    @staticmethod
    def _parse_sort_params(sort: str) -> tuple[str, str]:
        """Parse 'cost desc' → ('cost', 'DESC')."""
        parts = sort.rsplit(" ", 1)
        if len(parts) == 2 and parts[1].lower() in ("asc", "desc"):
            return parts[0], parts[1].upper()
        parts = sort.rsplit("_", 1)
        if len(parts) == 2 and parts[1] in ("asc", "desc"):
            return parts[0], parts[1].upper()
        return sort, "DESC"

    def _build_field_map(self, entity: str) -> dict[str, str]:
        """Buduje mapę gaql_field → alias SCHEMA dla encji.

        Dzięki temu client.query() zwraca klucze zgodne z SCHEMA:
        np. 'search_term_view.search_term' → 'term', 'ad_group.name' → 'adgroup'
        """
        schema = SCHEMA.get(entity, {})
        field_map = {}
        for alias, gaql_name in schema.get("fields", {}).items():
            field_map[gaql_name] = alias
            # Mapuj alternatywne pole biddingowe na ten sam klucz
            if gaql_name in BIDDING_ALT_FIELDS:
                field_map[BIDDING_ALT_FIELDS[gaql_name]] = alias
        for alias, gaql_name in schema.get("metrics", {}).items():
            field_map[gaql_name] = alias
        return field_map
