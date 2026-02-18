"""QueryEngine — buduje GAQL dynamicznie z parametrów."""

import logging
import re
import time
from datetime import datetime, timedelta

from gads.core.client import AdsClient
from gads.core.formatter import QueryResult
from gads.core.store import Store

log = logging.getLogger(__name__)

# Wersja Google Ads API, dla której SCHEMA został zwalidowany.
SCHEMA_API_VERSION = "v23"

_schema_checked = False


def check_api_version():
    """Sprawdza czy google-ads library pasuje do SCHEMA_API_VERSION.

    Loguje WARNING jeśli domyślna wersja API w bibliotece jest nowsza
    niż ta, na którą SCHEMA był walidowany.
    """
    global _schema_checked
    if _schema_checked:
        return
    _schema_checked = True

    try:
        import google.ads.googleads
        import os
        pkg_dir = os.path.dirname(google.ads.googleads.__file__)
        available = sorted(
            [d for d in os.listdir(pkg_dir) if d.startswith("v")],
            reverse=True,
        )
        if not available:
            return

        newest = available[0]  # np. "v24"
        if newest != SCHEMA_API_VERSION:
            log.warning(
                "Google Ads API ma nowa wersje (%s). GADS byl testowany "
                "na %s. Jesli cos nie dziala, napisz w Claude: "
                "\"Zaktualizuj GADS do %s\".",
                newest, SCHEMA_API_VERSION, newest,
            )
    except Exception:
        pass


# Schemat: encja → (resource, pola, metryki, segmenty)
SCHEMA: dict[str, dict] = {
    "campaigns": {
        "resource": "campaign",
        "fields": {
            "name": "campaign.name",
            "status": "campaign.status",
            "type": "campaign.advertising_channel_type",
            "bid_strategy": "campaign.bidding_strategy_type",
            "budget": "campaign_budget.amount_micros",
            "target_cpa": "campaign.target_cpa.target_cpa_micros",
            "target_roas": "campaign.target_roas.target_roas",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            "conversions": "metrics.conversions",
            "conv_value": "metrics.conversions_value",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
            "cpa": "metrics.cost_per_conversion",
            "search_impr_share": "metrics.search_impression_share",
            "search_lost_is_budget": "metrics.search_budget_lost_impression_share",
            "search_lost_is_rank": "metrics.search_rank_lost_impression_share",
        },
        "segments": ["date", "device", "network"],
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
            "conversions": "metrics.conversions",
            "conv_value": "metrics.conversions_value",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
            "cpa": "metrics.cost_per_conversion",
        },
        "segments": ["date", "device"],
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
            "conversions": "metrics.conversions",
            "conv_value": "metrics.conversions_value",
            "ctr": "metrics.ctr",
            "avg_cpc": "metrics.average_cpc",
            "cpa": "metrics.cost_per_conversion",
        },
        "segments": ["date", "device"],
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
            "strength": "ad_group_ad.strength",
            "campaign": "campaign.name",
            "adgroup": "ad_group.name",
        },
        "metrics": {
            "impressions": "metrics.impressions",
            "clicks": "metrics.clicks",
            "cost": "metrics.cost_micros",
            "conversions": "metrics.conversions",
            "ctr": "metrics.ctr",
        },
        "segments": [],
    },
}

# Pola metryczne w micros — do konwersji filtrów
MICROS_METRIC_KEYS = {"cost", "avg_cpc", "cpa", "budget", "target_cpa"}


class QueryEngine:
    def __init__(self, client: AdsClient, store: Store | None = None):
        self.client = client
        self.store = store
        check_api_version()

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

        # Metryki
        available_metrics = schema.get("metrics", {})
        if metrics:
            for m in metrics:
                if m in available_metrics:
                    select_parts.append(available_metrics[m])
        else:
            # Domyślne metryki: impressions, clicks, cost, conversions
            for default in ["impressions", "clicks", "cost", "conversions"]:
                if default in available_metrics:
                    select_parts.append(available_metrics[default])

        # Segment
        if segment_by and segment_by in schema.get("segments", []):
            select_parts.append(f"segments.{segment_by}")

        select_clause = ",\n  ".join(select_parts)

        # FROM
        from_clause = resource

        # WHERE
        where_parts = []

        # Date range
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
                end = datetime.now().strftime("%Y-%m-%d")
                start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
                where_parts.append(f'segments.date BETWEEN "{start}" AND "{end}"')

        # Custom filters
        if filters:
            for f in filters:
                gaql_filter = self._translate_filter(f, entity)
                where_parts.append(gaql_filter)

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
                ) -> QueryResult:
        """build + query + cache."""
        gaql = self.build(entity, fields, metrics, filters, segment_by,
                          sort, limit, days, date_from, date_to)

        # Date range dla cache
        if date_from and date_to:
            dr = (date_from, date_to)
        else:
            end = datetime.now().strftime("%Y-%m-%d")
            start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            dr = (start, end)

        # Cache check
        if self.store:
            cached = self.store.cache_get(self.client.account.id, gaql, dr[0], dr[1])
            if cached:
                return QueryResult(
                    data=cached.data, gaql=gaql, row_count=len(cached.data),
                    from_cache=True, execution_ms=0,
                    account_id=self.client.account.id, date_range=dr
                )

        # Execute — z mapowaniem pól SCHEMA
        field_map = self._build_field_map(entity)
        t0 = time.time()
        data = self.client.query(gaql, field_map=field_map)
        execution_ms = int((time.time() - t0) * 1000)

        # Cache put
        if self.store:
            self.store.cache_put(self.client.account.id, gaql, dr[0], dr[1], data)

        # Calculate derived metrics
        data = self._add_derived(data)

        return QueryResult(
            data=data, gaql=gaql, row_count=len(data),
            from_cache=False, execution_ms=execution_ms,
            account_id=self.client.account.id, date_range=dr
        )

    def _translate_filter(self, user_filter: str, entity: str) -> str:
        """Tłumaczy filtr użytkownika na GAQL."""
        schema = SCHEMA[entity]
        all_fields = {**schema["fields"], **schema.get("metrics", {})}

        result = user_filter
        for key, gaql_name in all_fields.items():
            if key in result:
                # Konwertuj wartość jeśli pole w micros
                if key in MICROS_METRIC_KEYS:
                    # Znajdź liczbę po operatorze i pomnóż × 1_000_000
                    pattern = rf'\b{re.escape(key)}\s*([><=!]+)\s*(\d+\.?\d*)'
                    match = re.search(pattern, result)
                    if match:
                        op = match.group(1)
                        val = float(match.group(2)) * 1_000_000
                        result = result.replace(match.group(0), f"{gaql_name} {op} {int(val)}")
                        continue
                result = result.replace(key, gaql_name)

        # Zamień AND/OR na GAQL
        result = result.replace(" AND ", " AND ").replace(" OR ", " OR ")
        return result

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
        """Dodaje wyliczane metryki: ROAS, CPA itp."""
        for row in data:
            cost = row.get("cost")
            conv = row.get("conversions")
            conv_value = row.get("conv_value")

            if cost and conv and conv > 0:
                row["cpa"] = round(cost / conv, 2)
            if cost and conv_value and cost > 0:
                row["roas"] = round(conv_value / cost, 2)

        return data

    def _build_field_map(self, entity: str) -> dict[str, str]:
        """Buduje mapę gaql_field → alias SCHEMA dla encji.

        Dzięki temu client.query() zwraca klucze zgodne z SCHEMA:
        np. 'search_term_view.search_term' → 'term', 'ad_group.name' → 'adgroup'
        """
        schema = SCHEMA.get(entity, {})
        field_map = {}
        for alias, gaql_name in schema.get("fields", {}).items():
            field_map[gaql_name] = alias
        for alias, gaql_name in schema.get("metrics", {}).items():
            field_map[gaql_name] = alias
        return field_map
