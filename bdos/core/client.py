"""AdsClient — wrapper na google-ads-python z konwersją danych i retry."""

import re
import time
from dataclasses import dataclass, field
from typing import Any

from google.ads.googleads.client import GoogleAdsClient as _GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException
from google.api_core.exceptions import ResourceExhausted

from bdos.core.registry import Account, Credentials
from bdos.core.store import Store
from bdos.core.core_learner import CoreLearner


class GaqlValidationError(Exception):
    """Błędy walidacji GAQL wykryte przed wysłaniem do API."""
    def __init__(self, message: str, issues: list | None = None):
        super().__init__(message)
        self.issues = issues or []


# Pola w micros (dziel przez 1_000_000)
MICROS_FIELDS = {
    "cost_micros", "average_cpc", "cost_per_conversion",
    "amount_micros", "target_cpa_micros",
    "campaign_budget.amount_micros",
    "campaign.target_cpa.target_cpa_micros",
    "campaign.maximize_conversions.target_cpa_micros",
}

# Enum mappingi (najczęstsze)
ENUM_MAPS = {
    "campaign.status": {0: "unspecified", 1: "unknown", 2: "enabled", 3: "paused", 4: "removed"},
    "campaign.advertising_channel_type": {
        0: "unspecified", 2: "search", 3: "display", 4: "shopping",
        5: "hotel", 6: "video", 7: "multi_channel", 8: "local",
        9: "smart", 10: "performance_max", 11: "local_services",
        13: "travel", 14: "demand_gen",
    },
    "campaign.bidding_strategy_type": {
        0: "unspecified", 2: "enhanced_cpc", 3: "manual_cpc",
        4: "manual_cpm", 5: "page_one_promoted", 6: "target_cpa",
        7: "target_outrank_share", 8: "target_roas", 9: "maximize_clicks",
        10: "maximize_conversions", 11: "maximize_conversion_value",
        12: "percent_cpc", 13: "manual_cpv", 14: "target_cpm",
        15: "target_impression_share", 16: "commission", 18: "manual_cpa",
        19: "fixed_cpm", 20: "target_cpv", 21: "target_cpc",
        22: "fixed_share_of_voice",
    },
    "ad_group_criterion.keyword.match_type": {
        0: "unspecified", 2: "exact", 3: "phrase", 4: "broad",
    },
    "ad_group_criterion.status": {0: "unspecified", 2: "enabled", 3: "paused", 4: "removed"},
    "geographic_view.location_type": {
        0: "unspecified", 2: "area_of_interest", 3: "location_of_presence",
    },
    "campaign.geo_target_type_setting.positive_geo_target_type": {
        0: "unspecified", 5: "presence_or_interest", 6: "search_interest", 7: "presence",
    },
    "campaign.geo_target_type_setting.negative_geo_target_type": {
        0: "unspecified", 4: "presence_or_interest", 5: "presence",
    },
    "campaign_criterion.proximity.radius_units": {
        0: "unspecified", 2: "miles", 3: "kilometers",
    },
    "segments.conversion_attribution_event_type": {
        0: "unspecified", 1: "unknown", 2: "impression",
        3: "interaction", 4: "engaged_view",
    },
    "segments.ad_network_type": {
        0: "unspecified", 1: "unknown", 2: "search", 3: "search_partners",
        4: "content", 5: "youtube_search", 6: "youtube_watch", 7: "mixed",
        8: "youtube", 9: "google_tv", 10: "google_owned_channels",
        11: "maps", 12: "demand_gen",
    },
    "change_event.change_resource_type": {
        0: "unspecified", 1: "unknown", 2: "ad", 3: "ad_group",
        4: "ad_group_criterion", 5: "campaign", 6: "campaign_budget",
        7: "ad_group_bid_modifier", 8: "campaign_criterion",
        9: "feed", 10: "feed_item", 11: "campaign_feed",
        12: "ad_group_feed", 13: "ad_group_ad", 14: "asset",
        15: "customer_asset", 16: "campaign_asset", 17: "ad_group_asset",
        18: "asset_set", 19: "asset_set_asset", 20: "campaign_asset_set",
    },
    "change_event.resource_change_operation": {
        0: "unspecified", 1: "unknown", 2: "create", 3: "update", 4: "remove",
    },
    "change_event.client_type": {
        0: "unspecified", 1: "unknown", 2: "google_ads_web_client",
        3: "google_ads_automated_rule", 4: "google_ads_scripts",
        5: "google_ads_bulk_upload", 6: "google_ads_api",
        7: "google_ads_editor", 8: "google_ads_mobile_app",
        9: "google_ads_recommendations", 10: "search_ads_360_sync",
        11: "search_ads_360_post", 12: "internal_tool",
        13: "other", 14: "google_ads_recommendations_subscription",
    },
}


@dataclass
class AdsClient:
    account: Account
    credentials: Credentials
    store: Store | None = None
    core_learner: CoreLearner | None = None
    _client: Any = field(default=None, repr=False)

    def __post_init__(self):
        config = {
            "client_id": self.credentials.client_id,
            "client_secret": self.credentials.client_secret,
            "refresh_token": self.credentials.refresh_token,
            "developer_token": self.credentials.developer_token,
            "use_proto_plus": False,
        }
        # Priorytet: mcc_id z konta > mcc_id z credentials
        mcc_id = getattr(self.account, "mcc_id", None) or self.credentials.mcc_id
        if mcc_id:
            config["login_customer_id"] = mcc_id
        self._client = _GoogleAdsClient.load_from_dict(config)

    def query(self, gaql: str, field_map: dict[str, str] | None = None,
              max_retries: int = 3) -> list[dict]:
        """Wykonaj GAQL, zwróć listę słowników z czystymi danymi.

        Args:
            gaql: zapytanie GAQL
            field_map: opcjonalna mapa gaql_field → alias (np. z SCHEMA)
            max_retries: ile razy ponowić przy rate limit
        """
        # Pre-flight: walidacja GAQL
        from bdos.engine.gaql_validator import GaqlValidator
        issues = GaqlValidator().validate(gaql)
        errors = [i for i in issues if i.level == "error"]
        if errors:
            msg = "Błędy w zapytaniu GAQL:\n" + "\n".join(
                f"  • {e.message}\n    → {e.suggestion}" for e in errors
            )
            raise GaqlValidationError(msg, issues=errors)

        t0 = time.time()
        error_msg = None
        select_fields = self._parse_select_fields(gaql)
        try:
            rows = self._execute_with_retry(gaql, max_retries)
            result = [self._convert_row(row, select_fields, field_map) for row in rows]
            return result
        except GaqlValidationError:
            raise
        except GoogleAdsException as e:
            error_msg = str(e)
            raise self._friendly_error(e) from e
        except Exception as e:
            error_msg = str(e)
            self._auto_record_error(error_msg)
            raise
        finally:
            duration_ms = int((time.time() - t0) * 1000)
            if self.store:
                self.store.log(
                    self.account.id, "query",
                    gaql[:200], "client",
                    duration_ms=duration_ms,
                    error=error_msg
                )

    def _execute_with_retry(self, gaql: str, max_retries: int) -> list:
        service = self._client.get_service("GoogleAdsService")
        customer_id = self.account.id.replace("-", "")

        for attempt in range(max_retries):
            try:
                response = service.search(customer_id=customer_id, query=gaql)
                return list(response)
            except ResourceExhausted:
                if attempt < max_retries - 1:
                    wait = 2 ** (attempt + 1)
                    time.sleep(wait)
                else:
                    raise

    def _convert_row(self, row, select_fields: list[str] | None = None,
                     field_map: dict[str, str] | None = None) -> dict:
        """Konwertuje wiersz protobuf na czysty dict z konwersją micros i enumów.

        Args:
            row: wiersz protobuf z Google Ads API
            select_fields: lista pól z SELECT (ogranicza ekstrakcję)
            field_map: mapa gaql_field → alias (nadpisuje _short_key)
        """
        result = {}
        fields = select_fields or self._get_field_names(row)
        for field_name in fields:
            value = self._get_nested_value(row, field_name)
            value = self._convert_value(field_name, value)
            # Użyj field_map jeśli podano, w.p.p. _short_key
            if field_map and field_name in field_map:
                key = field_map[field_name]
            else:
                key = self._short_key(field_name)
            result[key] = value
        return result

    def _get_field_names(self, row) -> list[str]:
        """Wyciąga nazwy pól z protobuf row."""
        names = []
        for resource_name in ["campaign", "ad_group", "ad_group_criterion",
                              "ad_group_ad", "campaign_budget", "metrics",
                              "segments", "search_term_view", "keyword_view",
                              "conversion_action", "change_event"]:
            try:
                resource = getattr(row, resource_name, None)
                if resource is not None:
                    for fd in resource.DESCRIPTOR.fields:
                        full_name = f"{resource_name}.{fd.name}"
                        names.append(full_name)
            except (AttributeError, TypeError):
                continue
        return names

    def _get_nested_value(self, row, field_name: str):
        """Pobiera wartość z zagnieżdżonego protobuf."""
        parts = field_name.split(".")
        obj = row
        for part in parts:
            obj = getattr(obj, part, None)
            if obj is None:
                return None
        return obj

    def _convert_value(self, field_name: str, value) -> Any:
        """Konwertuje micros→waluta, enum→string, protobuf→natywny Python."""
        if value is None:
            return None

        # Micros — sprawdź pełną ścieżkę i ostatni segment
        if isinstance(value, (int, float)):
            last_part = field_name.rsplit(".", 1)[-1]
            if field_name in MICROS_FIELDS or last_part in MICROS_FIELDS:
                return round(value / 1_000_000, 2)

        # CTR i inne ułamki → procenty
        if field_name in ("metrics.ctr", "metrics.conversion_rate"):
            if isinstance(value, (int, float)):
                return round(value * 100, 2)

        # Enumy
        if field_name in ENUM_MAPS:
            return ENUM_MAPS[field_name].get(value, str(value))

        # Konwertuj protobuf kontenery (RepeatedScalarContainer itp.) na natywne typy
        if hasattr(value, '__iter__') and not isinstance(value, (str, bytes)):
            try:
                return list(value)
            except TypeError:
                return str(value)

        return value

    def _short_key(self, field_name: str) -> str:
        """Skraca nazwy pól: metrics.cost_micros → cost, campaign.name → name."""
        parts = field_name.split(".")
        key = parts[-1]
        # Usuń _micros suffix po konwersji
        if key.endswith("_micros"):
            key = key[:-7]  # "cost_micros" → "cost"
            if key == "amount":
                key = "budget"
        # Prefixuj jeśli konflikt
        if len(parts) > 1 and parts[0] not in ("metrics", "segments"):
            parent = parts[-2] if len(parts) > 2 else parts[0]
            if key in ("name", "status", "id", "type"):
                key = f"{parent}_{key}" if parent != "campaign" else key
        return key

    def _parse_select_fields(self, gaql: str) -> list[str]:
        """Wyciąga nazwy pól z klauzuli SELECT w GAQL."""
        match = re.search(r'SELECT\s+(.*?)\s+FROM\s', gaql, re.DOTALL | re.IGNORECASE)
        if not match:
            return []
        fields_str = match.group(1)
        fields = [f.strip() for f in re.split(r'[,\n]', fields_str)]
        return [f for f in fields if f]

    def _friendly_error(self, exc: GoogleAdsException) -> Exception:
        """Zamień surowy błąd API na czytelny komunikat z sugestią naprawy."""
        raw = str(exc)

        # Sprawdź znane wzorce w CoreLearner
        known_fix = None
        if self.core_learner:
            known_fix = self.core_learner.match(raw)

        # Sprawdź KNOWN_FIXES z walidatora
        if not known_fix:
            from bdos.engine.gaql_validator import KNOWN_FIXES
            for pattern, fix_info in KNOWN_FIXES.items():
                if pattern in raw:
                    known_fix = {"message": fix_info["message"],
                                 "fix": fix_info["fix"]}
                    break

        if known_fix:
            msg = (f"{known_fix['message']}\n"
                   f"  → {known_fix['fix']}\n\n"
                   f"Szczegóły: {raw[:300]}")
        else:
            msg = f"Błąd Google Ads API:\n  {raw[:500]}"

        # Zapisz wzorzec jeśli nieznany
        if not known_fix:
            self._auto_record_error(raw)

        return RuntimeError(msg)

    def _auto_record_error(self, error_text: str):
        """Zapisz nieznany błąd w CoreLearner (jeśli nie pasuje do istniejącego wzorca)."""
        if not self.core_learner:
            return
        try:
            if not self.core_learner.match(error_text):
                short = error_text.split("\n")[0][:120]
                self.core_learner.record(
                    pattern=short,
                    message=f"Błąd API: {error_text[:200]}",
                    fix="Sprawdź zapytanie GAQL i nazwy pól.",
                )
        except Exception:
            pass

    def mutate(self, operations: list[dict], dry_run: bool = True) -> dict:
        """Wykonaj mutacje. dry_run=True domyślnie."""
        t0 = time.time()
        error_msg = None
        try:
            if dry_run:
                return {"executed": False, "operations": len(operations),
                        "preview": [str(op) for op in operations]}

            service = self._client.get_service("GoogleAdsService")
            customer_id = self.account.id.replace("-", "")
            response = service.mutate(customer_id=customer_id, mutate_operations=operations)
            return {
                "executed": True,
                "results": [str(r) for r in response.mutate_operation_responses]
            }
        except Exception as e:
            error_msg = str(e)
            self._auto_record_error(error_msg)
            raise
        finally:
            duration_ms = int((time.time() - t0) * 1000)
            if self.store:
                self.store.log(
                    self.account.id,
                    "mutate" if not dry_run else "mutate_preview",
                    f"{len(operations)} operations",
                    "client", duration_ms=duration_ms, error=error_msg
                )
