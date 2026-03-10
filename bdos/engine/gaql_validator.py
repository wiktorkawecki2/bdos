"""GaqlValidator — walidacja GAQL przed wysłaniem do API."""

import re
from dataclasses import dataclass


@dataclass
class GaqlIssue:
    level: str       # "error" | "warning"
    code: str        # "WHERE_NOT_IN_SELECT", "UNSUPPORTED_NE", ...
    message: str     # po polsku
    suggestion: str  # jak naprawić


# Znane wzorce błędów API → czytelne komunikaty
KNOWN_FIXES: dict[str, dict[str, str]] = {
    "field is not compatible": {
        "message": "BDOS sprawdził odpowiedź Google Ads — pola w zapytaniu nie mogą być pobrane razem",
        "fix": "Sprawdź czy wszystkie pola w SELECT mogą być pobrane razem "
               "(np. segmenty z metrykami). Patrz field_reference.json.",
    },
    "INVALID_ARGUMENT": {
        "message": "BDOS sprawdził odpowiedź Google Ads — zapytanie zawiera nieprawidłowe pole lub wartość",
        "fix": "Sprawdź nazwy pól i format wartości. Enumy muszą być "
               "w UPPERCASE i cudzysłowach (np. 'ENABLED').",
    },
    "QUERY_ERROR": {
        "message": "BDOS sprawdził odpowiedź Google Ads — zapytanie ma błąd składni",
        "fix": "Sprawdź składnię: SELECT pola FROM resource WHERE warunki. "
               "Pamiętaj: GAQL nie obsługuje OR ani !=.",
    },
    "AUTHORIZATION_ERROR": {
        "message": "BDOS sprawdził połączenie — brak uprawnień do tego konta",
        "fix": "Sprawdź credentials w ~/.bdos/credentials.yaml. "
               "Upewnij się że MCC ma dostęp do tego konta.",
    },
    "RESOURCE_EXHAUSTED": {
        "message": "BDOS sprawdził odpowiedź Google Ads — tymczasowy limit zapytań API",
        "fix": "Poczekaj chwilę i spróbuj ponownie. Google Ads API ma "
               "limity na liczbę zapytań na minutę.",
    },
}


# Zasoby Google Ads BEZ metryk — metrics.* w zapytaniu = błąd API
RESOURCES_WITHOUT_METRICS = {
    "bidding_strategy": (
        "bidding_strategy.resource_name, bidding_strategy.name, "
        "bidding_strategy.type, bidding_strategy.target_roas.target_roas, "
        "bidding_strategy.target_cpa.target_cpa_micros"
    ),
    "campaign_criterion": (
        "campaign.name, campaign_criterion.criterion_id, "
        "campaign_criterion.type, "
        "campaign_criterion.location.geo_target_constant, "
        "campaign_criterion.negative, campaign_criterion.bid_modifier"
    ),
    "campaign_budget": (
        "campaign_budget.resource_name, campaign_budget.amount_micros, "
        "campaign_budget.name, campaign_budget.explicitly_shared"
    ),
    "label": "label.resource_name, label.id, label.name",
    "campaign_label": (
        "label.name, campaign_label.resource_name, campaign.id"
    ),
    "customer": (
        "customer.id, customer.descriptive_name, "
        "customer.currency_code, customer.time_zone"
    ),
    "asset": "asset.resource_name, asset.name, asset.type",
    "asset_group": (
        "asset_group.resource_name, asset_group.name, "
        "asset_group.campaign, asset_group.status"
    ),
    "asset_set": "asset_set.resource_name, asset_set.name",
    "experiment": (
        "experiment.resource_name, experiment.name, "
        "experiment.status, experiment.experiment_type"
    ),
}

# Zasoby z engine.execute() equivalent — sugestia użycia engine
RESOURCES_WITH_ENGINE = {
    "campaign": "campaigns",
    "ad_group": "adgroups",
    "keyword_view": "keywords",
    "search_term_view": "search_terms",
    "ad_group_ad": "ads",
    "geographic_view": "geo_performance",
    "user_location_view": "user_locations",
    "change_event": "change_history",
    "campaign_search_term_insight": "pmax_search_terms",
}


class GaqlValidator:
    """Waliduje zapytania GAQL przed wysłaniem do API."""

    def validate(self, gaql: str) -> list[GaqlIssue]:
        """Sprawdź GAQL i zwróć listę problemów."""
        issues: list[GaqlIssue] = []
        issues.extend(self._check_where_in_select(gaql))
        issues.extend(self._check_unsupported_operators(gaql))
        issues.extend(self._check_unsupported_offset(gaql))
        issues.extend(self._check_metrics_on_metricless_resource(gaql))
        issues.extend(self._check_micros_values(gaql))
        return issues

    def _check_where_in_select(self, gaql: str) -> list[GaqlIssue]:
        """Sprawdź czy pola z WHERE są w SELECT."""
        select_match = re.search(
            r'SELECT\s+(.*?)\s+FROM\s', gaql, re.DOTALL | re.IGNORECASE
        )
        where_match = re.search(
            r'WHERE\s+(.*?)(?:\s+ORDER\s|\s+LIMIT\s|$)', gaql,
            re.DOTALL | re.IGNORECASE,
        )
        if not select_match or not where_match:
            return []

        select_fields = {
            f.strip() for f in re.split(r'[,\n]', select_match.group(1)) if f.strip()
        }
        where_clause = where_match.group(1)

        # Wyciągnij pola z WHERE (resource.field lub resource.field.subfield)
        where_fields = set(re.findall(
            r'(\w+(?:\.\w+)+)\s*(?:[><=!]|IN\b|NOT\s+IN\b|LIKE\b|BETWEEN\b|DURING\b|CONTAINS\b|IS\b)',
            where_clause, re.IGNORECASE,
        ))

        issues: list[GaqlIssue] = []
        for field in where_fields:
            # segments.date jest wyjątkiem — nie trzeba w SELECT
            if field == "segments.date":
                continue
            # base_filters (np. campaign_criterion.type) mogą nie być w SELECT
            if field.endswith(".type") and "criterion" in field:
                continue
            if field not in select_fields:
                issues.append(GaqlIssue(
                    level="error",
                    code="WHERE_NOT_IN_SELECT",
                    message=f"Pole '{field}' jest w WHERE ale nie w SELECT",
                    suggestion=f"Dodaj '{field}' do SELECT albo usuń z WHERE.",
                ))
        return issues

    def _check_unsupported_operators(self, gaql: str) -> list[GaqlIssue]:
        """Sprawdź czy GAQL nie zawiera nieobsługiwanych operatorów."""
        where_match = re.search(
            r'WHERE\s+(.*?)(?:\s+ORDER\s|\s+LIMIT\s|$)', gaql,
            re.DOTALL | re.IGNORECASE,
        )
        if not where_match:
            return []

        where_clause = where_match.group(1)
        # Usuń wartości w cudzysłowach żeby nie matchować operatorów w stringach
        # np. campaign.name = 'Brand OR Competitor' nie powinno triggerować UNSUPPORTED_OR
        clean_where = re.sub(r"'[^']*'", "''", where_clause)
        clean_where = re.sub(r'"[^"]*"', '""', clean_where)
        issues: list[GaqlIssue] = []

        # != operator
        if re.search(r'!=', clean_where):
            issues.append(GaqlIssue(
                level="error",
                code="UNSUPPORTED_NE",
                message="GAQL nie obsługuje operatora '!='",
                suggestion="Użyj 'NOT IN' zamiast '!='. "
                           "Np. zamiast 'status != PAUSED' → "
                           "'status NOT IN ('PAUSED')'.",
            ))

        # OR operator
        if re.search(r'\bOR\b', clean_where, re.IGNORECASE):
            issues.append(GaqlIssue(
                level="error",
                code="UNSUPPORTED_OR",
                message="GAQL nie obsługuje operatora OR",
                suggestion="Wykonaj osobne zapytania dla każdego warunku "
                           "i połącz wyniki w Pythonie.",
            ))

        return issues

    def _check_unsupported_offset(self, gaql: str) -> list[GaqlIssue]:
        """Sprawdź czy GAQL nie zawiera OFFSET (nieobsługiwany)."""
        if re.search(r'\bOFFSET\b', gaql, re.IGNORECASE):
            return [GaqlIssue(
                level="error",
                code="UNSUPPORTED_OFFSET",
                message="GAQL nie obsługuje OFFSET",
                suggestion="Usuń OFFSET. Użyj tylko LIMIT. "
                           "Stronicowanie obsługiwane automatycznie "
                           "przez client.query() (next_page_token).",
            )]
        return []

    def _check_metrics_on_metricless_resource(self, gaql: str) -> list[GaqlIssue]:
        """Sprawdź czy zapytanie nie używa metrics.* na zasobie bez metryk."""
        from_match = re.search(r'FROM\s+(\w+)', gaql, re.IGNORECASE)
        if not from_match:
            return []

        resource = from_match.group(1)
        if resource not in RESOURCES_WITHOUT_METRICS:
            return []

        available_fields = RESOURCES_WITHOUT_METRICS[resource]
        issues: list[GaqlIssue] = []

        # Szukaj metrics.* w SELECT lub WHERE
        if re.search(r'metrics\.', gaql, re.IGNORECASE):
            issues.append(GaqlIssue(
                level="error",
                code="METRICS_ON_METRICLESS",
                message=(
                    f"Zasób '{resource}' NIE MA metryk — "
                    f"nie można użyć metrics.* w zapytaniu"
                ),
                suggestion=(
                    f"Usuń metrics.* z SELECT i WHERE. "
                    f"Dostępne pola: {available_fields}"
                ),
            ))

        # Sprawdź engine equivalent — sugestia
        if resource in RESOURCES_WITH_ENGINE:
            entity = RESOURCES_WITH_ENGINE[resource]
            issues.append(GaqlIssue(
                level="warning",
                code="USE_ENGINE",
                message=(
                    f"Zasób '{resource}' jest dostępny przez "
                    f"engine.execute(entity='{entity}')"
                ),
                suggestion=(
                    f"engine.execute() automatycznie obsługuje poprawne klucze, "
                    f"cache i agregację. Użyj zamiast client.query()."
                ),
            ))

        return issues

    def _check_micros_values(self, gaql: str) -> list[GaqlIssue]:
        """Sprawdź podejrzane wartości micros (za małe)."""
        where_match = re.search(
            r'WHERE\s+(.*?)(?:\s+ORDER\s|\s+LIMIT\s|$)', gaql,
            re.DOTALL | re.IGNORECASE,
        )
        if not where_match:
            return []

        where_clause = where_match.group(1)
        issues: list[GaqlIssue] = []

        # Szukaj _micros z wartością < 10_000 (podejrzanie mało)
        for match in re.finditer(
            r'(\w+_micros)\s*[><=]+\s*(\d+)', where_clause
        ):
            field_name = match.group(1)
            value = int(match.group(2))
            if value < 10_000:
                issues.append(GaqlIssue(
                    level="warning",
                    code="SUSPICIOUS_MICROS",
                    message=f"Wartość {value} dla '{field_name}' wygląda "
                            f"podejrzanie nisko — pamiętaj że micros = "
                            f"kwota × 1 000 000",
                    suggestion=f"Jeśli chodzi o {value / 1_000_000:.2f} "
                               f"w walucie → wartość OK. Jeśli o {value} "
                               f"w walucie → użyj {value * 1_000_000}.",
                ))

        return issues
