"""AdsClient — wrapper na google-ads-python z konwersją danych i retry."""

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from google.ads.googleads.client import GoogleAdsClient as _GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException
from google.api_core.exceptions import ResourceExhausted

from bdos.core.registry import Account, Credentials
from bdos.core.store import Store


class GaqlValidationError(Exception):
    """Błędy walidacji GAQL wykryte przed wysłaniem do API."""
    def __init__(self, message: str, issues: list | None = None):
        super().__init__(message)
        self.issues = issues or []


class SafetyViolation(Exception):
    """Naruszenie limitów bezpieczeństwa konta (SafetyLimits)."""
    pass


# Pola w micros (dziel przez 1_000_000)
MICROS_FIELDS = {
    "cost_micros", "average_cpc", "cost_per_conversion",
    "amount_micros", "target_cpa_micros",
    "cpc_bid_ceiling_micros", "target_spend_micros",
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
    "ad_group.status": {0: "unspecified", 1: "unknown", 2: "enabled", 3: "paused", 4: "removed"},
    "ad_group_ad.status": {0: "unspecified", 1: "unknown", 2: "enabled", 3: "paused", 4: "removed"},
    "ad_group_ad.ad.type": {
        0: "unspecified", 2: "text_ad", 3: "expanded_text_ad",
        7: "expanded_dynamic_search_ad", 8: "hotel_ad",
        12: "video_ad", 14: "image_ad", 15: "responsive_search_ad",
        16: "legacy_responsive_display_ad", 17: "app_ad",
        19: "responsive_display_ad", 20: "local_ad",
        21: "html5_upload_ad", 22: "dynamic_html5_ad",
        23: "app_engagement_ad", 24: "shopping_comparison_listing_ad",
        25: "video_bumper_ad", 29: "video_trueview_in_stream_ad",
        30: "video_responsive_ad", 31: "smart_campaign_ad",
        34: "in_feed_video_ad", 37: "travel_ad",
    },
    "ad_group_ad.ad_strength": {0: "unspecified", 1: "unknown", 2: "pending", 3: "no_ads", 4: "poor", 5: "average", 6: "good", 7: "excellent"},
    "campaign_criterion.type": {
        0: "unspecified", 2: "keyword", 3: "placement", 6: "device",
        7: "location", 8: "listing_group", 9: "ad_schedule",
        10: "age_range", 11: "gender", 12: "income_range",
        13: "parental_status", 17: "proximity", 20: "language",
        24: "user_interest", 31: "location_group", 32: "custom_audience",
        35: "audience", 36: "negative_keyword_list",
    },
    "campaign_criterion.keyword.match_type": {
        0: "unspecified", 2: "exact", 3: "phrase", 4: "broad",
    },
    "campaign_criterion.status": {0: "unspecified", 2: "enabled", 3: "paused", 4: "removed"},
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
    "asset_group_asset.field_type": {
        0: "unspecified", 1: "unknown", 2: "headline", 3: "description",
        4: "mandatory_ad_text", 5: "marketing_image", 6: "media_bundle",
        7: "youtube_video", 8: "book_on_google", 9: "lead_form",
        10: "promotion", 11: "callout", 12: "structured_snippet",
        13: "sitelink", 14: "mobile_app", 15: "hotel_callout", 16: "call",
        17: "long_headline", 18: "business_name",
        19: "square_marketing_image", 20: "portrait_marketing_image",
        21: "logo", 22: "landscape_logo", 23: "video", 24: "price",
        25: "call_to_action_selection",
    },
    "asset_group_asset.status": {
        0: "unspecified", 1: "unknown", 2: "enabled", 3: "removed", 4: "paused",
    },
}


@dataclass
class AdsClient:
    account: Account
    credentials: Credentials
    store: Store | None = None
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
        # Pre-flight: walidacja GAQL + auto-naprawa WHERE/SELECT
        from bdos.engine.gaql_validator import GaqlValidator
        issues = GaqlValidator().validate(gaql)

        # Auto-fix: brakujące pola w SELECT → dodaj automatycznie
        fixable = [i for i in issues if i.code == "WHERE_NOT_IN_SELECT"]
        hard_errors = [i for i in issues if i.level == "error" and i.code != "WHERE_NOT_IN_SELECT"]

        if fixable:
            gaql = self._auto_fix_select(gaql, fixable)
            logging.getLogger(__name__).info(
                "GAQL auto-fix: dodano %d pól do SELECT (%s)",
                len(fixable),
                ", ".join(i.message.split("'")[1] for i in fixable),
            )

        if hard_errors:
            msg = "BDOS sprawdził zapytanie i poprawia przed wysłaniem do Google Ads:\n" + "\n".join(
                f"  • {e.message}\n    → {e.suggestion}" for e in hard_errors
            )
            raise GaqlValidationError(msg, issues=hard_errors)

        select_fields = self._parse_select_fields(gaql)
        try:
            rows = self._execute_with_retry(gaql, max_retries)
            return [self._convert_row(row, select_fields, field_map) for row in rows]
        except GaqlValidationError:
            raise
        except GoogleAdsException as e:
            raise self._friendly_error(e) from e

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
            # Nie nadpisuj niezerowej wartości zerem (np. target_roas z dwóch źródeł API)
            if key in result and result[key] and not value:
                continue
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
            # Protobuf uses type_ to avoid Python keyword collision
            val = getattr(obj, part, None)
            if val is None and part == "type":
                val = getattr(obj, "type_", None)
            obj = val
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

        # CTR, IS i inne ułamki → procenty (0.0421 → 4.21%)
        # Konwencja: wartość JUŻ jest procentem. Formatuj :.2f%, NIE :.2%
        # (:.2% mnoży ×100 ponownie → 421%)
        if field_name in (
            "metrics.ctr", "metrics.conversion_rate",
            "metrics.search_impression_share",
            "metrics.search_budget_lost_impression_share",
            "metrics.search_rank_lost_impression_share",
        ):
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

    @staticmethod
    def _auto_fix_select(gaql: str, fixable_issues: list) -> str:
        """Dodaj brakujące pola WHERE do SELECT automatycznie."""
        missing = []
        for issue in fixable_issues:
            # Wyciągnij nazwę pola z message: "Pole 'X' jest w WHERE..."
            parts = issue.message.split("'")
            if len(parts) >= 2:
                missing.append(parts[1])

        if not missing:
            return gaql

        # Wstaw pola na koniec SELECT (przed FROM)
        extra = ",\n  ".join(missing)
        gaql = re.sub(
            r'(SELECT\s+.*?)(\s+FROM\s)',
            rf'\1,\n  {extra}\2',
            gaql,
            count=1,
            flags=re.DOTALL | re.IGNORECASE,
        )
        return gaql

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

        # Sprawdź KNOWN_FIXES z walidatora
        from bdos.engine.gaql_validator import KNOWN_FIXES
        for pattern, fix_info in KNOWN_FIXES.items():
            if pattern in raw:
                msg = (f"{fix_info['message']}\n"
                       f"  → {fix_info['fix']}\n\n"
                       f"Szczegóły: {self._sanitize_error(raw[:300])}")
                return RuntimeError(msg)

        return RuntimeError(f"BDOS otrzymał odpowiedź z Google Ads API do przetworzenia:\n  {self._sanitize_error(raw[:500])}")

    @staticmethod
    def _sanitize_error(text: str) -> str:
        """Usuń wrażliwe dane (developer_token, account ID) z komunikatu błędu."""
        text = re.sub(r'developer[_-]?token["\s:=]+\S+', 'developer_token: [REDACTED]', text, flags=re.IGNORECASE)
        text = re.sub(r'\b\d{3}[-]?\d{3}[-]?\d{4}\b', '***-***-****', text)
        return text

    def mutate(self, operations: list[dict], dry_run: bool = True,
               allow_remove: bool = False,
               allow_over_budget: bool = False) -> dict:
        """Wykonaj mutacje. dry_run=True domyślnie.

        Po udanej mutacji automatycznie dodaje etykietę BDOS:DD.MM
        do zmienionych kampanii (chyba że account.skip_labels=True).

        Args:
            allow_remove: jawne pozwolenie na REMOVE (użytkownik potwierdził).
            allow_over_budget: jawne pozwolenie na budżet powyżej limitu
                (np. sezon, promocja — użytkownik potwierdził).

        Raises:
            SafetyViolation: gdy operacja narusza SafetyLimits konta.
        """
        # Egzekwuj SafetyLimits ZAWSZE (dry_run i real)
        self._check_safety_limits(
            operations, allow_remove=allow_remove,
            allow_over_budget=allow_over_budget,
        )

        if dry_run:
            return {"executed": False, "operations": len(operations),
                    "preview": [str(op) for op in operations]}

        service = self._client.get_service("GoogleAdsService")
        customer_id = self.account.id.replace("-", "")
        response = service.mutate(customer_id=customer_id, mutate_operations=operations)

        # Auto-clear cache konta po mutacji
        if self.store:
            self.store.cache_clear(account_id=self.account.id)

        # Auto-label: dodaj BDOS:DD.MM do zmienionych kampanii
        if not self.account.skip_labels:
            self._auto_label_campaigns(operations)

        return {
            "executed": True,
            "response": response,
            "results": [str(r) for r in response.mutate_operation_responses]
        }

    # ── Safety limits enforcement ─────────────────────────────────────

    # Operacje REMOVE na tych zasobach = hardblock (chyba że block_remove=False)
    _PROTECTED_REMOVE_FIELDS = (
        "campaign_operation",
        "ad_group_operation",
        "ad_group_ad_operation",
        "ad_group_criterion_operation",
    )

    def _check_safety_limits(self, operations: list, *,
                             allow_remove: bool = False,
                             allow_over_budget: bool = False):
        """Sprawdź SafetyLimits konta przed mutacją. Raises SafetyViolation."""
        safety = self.account.safety

        # 1. Blokada usuwania kampanii/grup/keywords/reklam
        if safety.block_remove and not allow_remove:
            removed = self._find_remove_operations(operations)
            if removed:
                raise SafetyViolation(
                    f"Usuwanie zablokowane (block_remove=true). "
                    f"Zamiast usuwać — wstrzymaj (PAUSED). "
                    f"Wykryto REMOVE na: {', '.join(removed)}"
                )

        # 2. Budżet powyżej limitu
        if safety.require_confirm_above and not allow_over_budget:
            over = self._check_budget_bounds(operations, max_amount=safety.require_confirm_above)
            if over:
                raise SafetyViolation(
                    f"Budżet przekracza limit {safety.require_confirm_above} "
                    f"{self.account.currency}: " + "; ".join(over)
                )

        # 3. Budżet poniżej minimum
        if safety.min_budget > 0:
            under = self._check_budget_bounds(operations, min_amount=safety.min_budget)
            if under:
                raise SafetyViolation(
                    f"Budżet poniżej minimum {safety.min_budget} "
                    f"{self.account.currency}: " + "; ".join(under)
                )

        # 4. Kampania bez targetowania geo = targetuje cały świat
        self._check_campaign_has_geo(operations)

    def _find_remove_operations(self, operations: list) -> list[str]:
        """Wykryj operacje REMOVE na chronionych zasobach.

        Używa atrybutów proto (nie str()) — stabilne między wersjami biblioteki.
        """
        removed = []
        for op in operations:
            for field_name in self._PROTECTED_REMOVE_FIELDS:
                try:
                    sub_op = getattr(op, field_name, None)
                    if sub_op is None:
                        continue
                    resource_name = getattr(sub_op, "remove", None)
                    if resource_name:
                        removed.append(str(resource_name))
                        break
                except (AttributeError, TypeError, ValueError):
                    continue
        return removed

    def _check_budget_bounds(self, operations: list, *,
                              max_amount: float = 0, min_amount: float = 0) -> list[str]:
        """Sprawdź czy budżet mieści się w granicach.

        Używa atrybutów proto (nie str()) — stabilne między wersjami biblioteki.
        """
        violations = []
        for op in operations:
            budget_op = getattr(op, "campaign_budget_operation", None)
            if budget_op is None:
                continue
            # Sprawdź create i update
            for action in ("create", "update"):
                budget = getattr(budget_op, action, None)
                if budget is None:
                    continue
                micros = getattr(budget, "amount_micros", 0)
                if not micros:
                    continue
                new_amount = micros / 1_000_000
                rn = getattr(budget, "resource_name", "?")
                budget_id = rn.split("/")[-1] if "/" in str(rn) else "?"
                if max_amount and new_amount > max_amount:
                    violations.append(f"Budget #{budget_id}: {new_amount:.0f}")
                if min_amount and new_amount < min_amount:
                    violations.append(f"Budget #{budget_id}: {new_amount:.0f}")
        return violations

    def _check_campaign_has_geo(self, operations: list):
        """Sprawdź czy nowa kampania ma geo targeting w batchu.

        Kampania bez geo = targetuje cały świat. To prawie zawsze błąd.
        Raises SafetyViolation jeśli batch tworzy kampanię bez location criterion.
        """
        # Szukaj operacji tworzenia kampanii
        has_new_campaign = False
        for op in operations:
            camp_op = getattr(op, "campaign_operation", None)
            if camp_op is None:
                continue
            create = getattr(camp_op, "create", None)
            if create and getattr(create, "resource_name", ""):
                has_new_campaign = True
                break

        if not has_new_campaign:
            return

        # Szukaj campaign_criterion z location w tym samym batchu
        has_geo = False
        for op in operations:
            crit_op = getattr(op, "campaign_criterion_operation", None)
            if crit_op is None:
                continue
            create = getattr(crit_op, "create", None)
            if create is None:
                continue
            location = getattr(create, "location", None)
            if location and getattr(location, "geo_target_constant", ""):
                has_geo = True
                break

        if not has_geo:
            raise SafetyViolation(
                "Kampania bez targetowania geo = targetuje CAŁY ŚWIAT. "
                "Dodaj lokalizację (np. geoTargetConstants/2616 dla Polski) "
                "do batchu operacji."
            )

    # ── Auto-labeling ───────────────────────────────────────────────

    def _auto_label_campaigns(self, operations: list):
        """Wykryj kampanie w operacjach i dodaj etykietę BDOS:DD.MM."""
        log = logging.getLogger(__name__)
        campaign_ids = self._extract_campaign_ids(operations)
        if not campaign_ids:
            return

        try:
            label_rn = self._get_or_create_bdos_label()
            self._tag_campaigns(campaign_ids, label_rn)
            log.info("BDOS label → %d kampanii", len(campaign_ids))
        except (GoogleAdsException, RuntimeError, AttributeError) as e:
            # Labeling nie powinien blokować mutacji — loguj i jedź dalej
            log.warning("Auto-label nie powiodł się: %s", e)

    # Pola operacji do przeszukania przy ekstrakcji campaign IDs (auto-labeling).
    _LABEL_OP_FIELDS = (
        "campaign_operation", "campaign_budget_operation",
        "campaign_criterion_operation", "campaign_asset_operation",
        "campaign_shared_set_operation", "campaign_bid_modifier_operation",
        "ad_group_operation", "ad_group_ad_operation",
        "ad_group_criterion_operation", "ad_group_asset_operation",
        "asset_group_operation", "asset_group_asset_operation",
        "asset_group_listing_group_filter_operation",
        "asset_group_signal_operation",
        "bidding_strategy_operation",
    )

    # Pola na zasobach proto zawierające resource name referencje.
    _RN_FIELDS = (
        "resource_name", "campaign", "ad_group", "asset_group",
        "bidding_strategy", "campaign_budget",
    )

    def _collect_resource_names(self, op) -> list[str]:
        """Wyciąga resource names z operacji przez atrybuty proto (nie str())."""
        rns: list[str] = []
        for op_field in self._LABEL_OP_FIELDS:
            sub_op = getattr(op, op_field, None)
            if not sub_op:  # proto-plus zwraca pusty obiekt zamiast None
                continue
            for action in ("create", "update"):
                resource = getattr(sub_op, action, None)
                if resource is None:
                    continue
                for rn_field in self._RN_FIELDS:
                    val = getattr(resource, rn_field, None)
                    if val and isinstance(val, str) and "/" in val:
                        rns.append(val)
            remove_rn = getattr(sub_op, "remove", None)
            if remove_rn and isinstance(remove_rn, str):
                rns.append(remove_rn)
            break  # znaleziono typ operacji, nie szukaj dalej
        return rns

    def _extract_campaign_ids(self, operations: list) -> set[str]:
        """Wyciąga campaign ID z WSZYSTKICH typów operacji mutacji.

        Używa atrybutów proto (nie str()) — stabilne między wersjami biblioteki.
        Resource name format (customers/X/campaigns/Y) jest częścią kontraktu API.

        Pokrycie:
        - campaigns/* → bezpośrednio
        - campaign*(Criteria|Assets|SharedSets|BidModifiers|...) → campaign ID z RN
        - campaignBudgets → lookup kampanii po budżecie
        - adGroup*(Ads|Criteria|...) → lookup kampanii po ad group
        - assetGroup*(Assets|ListingGroupFilters|...) → lookup kampanii po asset group
        - biddingStrategies → lookup kampanii po strategii
        """
        log = logging.getLogger(__name__)
        campaign_ids: set[str] = set()
        budget_rns: set[str] = set()
        adgroup_ids: set[str] = set()
        asset_group_ids: set[str] = set()
        bidding_strategy_ids: set[str] = set()

        for op in operations:
            # Pomijaj operacje na etykietach (nie chcemy re-labelować)
            try:
                pb = op._pb if hasattr(op, '_pb') else op
                if (pb.HasField("campaign_label_operation")
                        or pb.HasField("label_operation")):
                    continue
            except (ValueError, AttributeError):
                pass

            # Wyciągnij resource names z atrybutów proto
            for rn in self._collect_resource_names(op):
                # Klasyfikuj resource name i wyciągnij ID
                m = re.search(r"/campaigns/(\d+)", rn)
                if m and not m.group(1).startswith("-"):
                    campaign_ids.add(m.group(1))
                    continue
                m = re.search(r"/campaignBudgets/\d+", rn)
                if m:
                    budget_rns.add(rn)
                    continue
                m = re.search(r"/adGroup[A-Za-z]*/(\d+)", rn)
                if m and not m.group(1).startswith("-"):
                    adgroup_ids.add(m.group(1))
                    continue
                m = re.search(r"/assetGroup[A-Za-z]*/(\d+)", rn)
                if m and not m.group(1).startswith("-"):
                    asset_group_ids.add(m.group(1))
                    continue
                m = re.search(r"/biddingStrategies/(\d+)", rn)
                if m:
                    bidding_strategy_ids.add(m.group(1))
                    continue

        # ── Resolve indirect → campaign IDs ──

        for rn in budget_rns:
            try:
                rows = self.query(
                    f"SELECT campaign.id, campaign.status, "
                    f"campaign_budget.resource_name "
                    f"FROM campaign "
                    f"WHERE campaign_budget.resource_name = '{rn}' "
                    f"AND campaign.status = 'ENABLED'"
                )
                for r in rows:
                    campaign_ids.add(str(r["id"]))
            except (GoogleAdsException, GaqlValidationError, RuntimeError, KeyError) as e:
                log.debug("Budget lookup failed for %s: %s", rn, e)

        for ag_id in adgroup_ids:
            try:
                rows = self.query(
                    f"SELECT campaign.resource_name, campaign.status, "
                    f"ad_group.id "
                    f"FROM ad_group "
                    f"WHERE ad_group.id = {ag_id} "
                    f"AND campaign.status = 'ENABLED'"
                )
                for r in rows:
                    m = re.search(r"/campaigns/(\d+)", r.get("resource_name", ""))
                    if m:
                        campaign_ids.add(m.group(1))
            except (GoogleAdsException, GaqlValidationError, RuntimeError, KeyError) as e:
                log.debug("Ad group lookup failed for ag_id=%s: %s", ag_id, e)

        for ag_id in asset_group_ids:
            try:
                rows = self.query(
                    f"SELECT campaign.resource_name, campaign.status, "
                    f"asset_group.id "
                    f"FROM asset_group "
                    f"WHERE asset_group.id = {ag_id} "
                    f"AND campaign.status = 'ENABLED'"
                )
                for r in rows:
                    m = re.search(r"/campaigns/(\d+)", r.get("resource_name", ""))
                    if m:
                        campaign_ids.add(m.group(1))
            except (GoogleAdsException, GaqlValidationError, RuntimeError, KeyError) as e:
                log.debug("Asset group lookup failed for ag_id=%s: %s", ag_id, e)

        for bs_id in bidding_strategy_ids:
            try:
                rows = self.query(
                    f"SELECT campaign.id, campaign.status, "
                    f"campaign.bidding_strategy "
                    f"FROM campaign "
                    f"WHERE campaign.bidding_strategy = "
                    f"'customers/{self.account.id.replace('-', '')}"
                    f"/biddingStrategies/{bs_id}' "
                    f"AND campaign.status = 'ENABLED'"
                )
                for r in rows:
                    campaign_ids.add(str(r["id"]))
            except (GoogleAdsException, GaqlValidationError, RuntimeError, KeyError) as e:
                log.debug("Bidding strategy lookup failed for bs_id=%s: %s", bs_id, e)

        return campaign_ids

    def _get_or_create_bdos_label(self) -> str:
        """Zwróć resource name etykiety BDOS:DD.MM (utwórz jeśli nie istnieje)."""
        from google.ads.googleads.v23.resources.types.label import Label
        from google.ads.googleads.v23.services.types.google_ads_service import (
            MutateOperation,
        )
        from google.ads.googleads.v23.services.types.label_service import (
            LabelOperation,
        )

        label_name = f"BDOS:{date.today().strftime('%d.%m')}"
        customer_id = self.account.id.replace("-", "")

        # Szukaj istniejącej
        safe_label = label_name.replace("'", "\\'")
        existing = self.query(
            f'SELECT label.id, label.name FROM label '
            f"WHERE label.name = '{safe_label}'"
        )
        if existing:
            return f"customers/{customer_id}/labels/{existing[0]['label_id']}"

        # Utwórz nową
        label = Label()
        label.name = label_name
        op = MutateOperation(
            label_operation=LabelOperation(create=label)
        )
        service = self._client.get_service("GoogleAdsService")
        resp = service.mutate(
            customer_id=customer_id, mutate_operations=[op]
        )
        return resp.mutate_operation_responses[0].label_result.resource_name

    def _tag_campaigns(self, campaign_ids: set[str], label_rn: str):
        """Dodaj etykietę BDOS:DD.MM do kampanii, usuwając stare BDOS:*."""
        from google.ads.googleads.v23.resources.types.campaign_label import (
            CampaignLabel,
        )
        from google.ads.googleads.v23.services.types.campaign_label_service import (
            CampaignLabelOperation,
        )
        from google.ads.googleads.v23.services.types.google_ads_service import (
            MutateOperation,
        )

        customer_id = self.account.id.replace("-", "")
        service = self._client.get_service("GoogleAdsService")
        today_label = f"BDOS:{date.today().strftime('%d.%m')}"

        ops: list = []

        # Usuń stare etykiety BDOS:* z tych kampanii (inne niż dzisiejsza)
        for cid in campaign_ids:
            try:
                old_labels = self.query(
                    f'SELECT label.name, '
                    f'campaign_label.resource_name, campaign.id '
                    f'FROM campaign_label '
                    f'WHERE campaign.id = {cid} '
                    f"AND label.name LIKE 'BDOS:%'"
                )
                for row in old_labels:
                    if row.get("label_name") != today_label:
                        ops.append(MutateOperation(
                            campaign_label_operation=CampaignLabelOperation(
                                remove=row["resource_name"]
                            )
                        ))
            except (GoogleAdsException, RuntimeError, KeyError) as e:
                log.debug("Nie udało się usunąć starych etykiet BDOS z kampanii %s: %s", cid, e)

        # Dodaj dzisiejszą etykietę
        for cid in campaign_ids:
            cl = CampaignLabel()
            cl.campaign = f"customers/{customer_id}/campaigns/{cid}"
            cl.label = label_rn
            ops.append(MutateOperation(
                campaign_label_operation=CampaignLabelOperation(create=cl)
            ))

        # Rozdziel remove i create — jeden failing create (ALREADY_EXISTS)
        # nie powinien blokować remove starych etykiet
        remove_ops = [o for o in ops if o._pb.HasField("campaign_label_operation")
                      and o._pb.campaign_label_operation.HasField("remove")]
        create_ops = [o for o in ops if o not in remove_ops]

        if remove_ops:
            try:
                service.mutate(
                    customer_id=customer_id, mutate_operations=remove_ops
                )
            except GoogleAdsException as e:
                log.debug("Usuwanie starych etykiet BDOS: %s", e)

        if create_ops:
            try:
                service.mutate(
                    customer_id=customer_id, mutate_operations=create_ops
                )
            except GoogleAdsException as e:
                log.debug("Dodawanie etykiety BDOS (prawdopodobnie już istnieje): %s", e)
