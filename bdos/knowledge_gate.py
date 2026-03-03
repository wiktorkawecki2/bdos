"""Hook PreToolUse — wstrzykuje kontekst SCHEMA przy skryptach API.

Zamiast blokować i kazać czytać 400-liniowy plik,
hook parsuje komendę, wykrywa entity i podaje odpowiednie klucze
w punkcie użycia — tuż przed uruchomieniem skryptu.
"""

import json
import re
import sys
from pathlib import Path

API_PATTERNS = [
    "connect(",
    "engine.execute",
    "client.query",
    "client.mutate",
    "ctx.engine",
    "ctx.client",
    "Registry(",
    "ctx.reg",
    "RuleEngine(",
    ".findings",
    "ctx.account",
    ".account.",
]

SCHEMA = {
    "campaigns": {
        "fields": "name, status, type, bid_strategy, budget, target_cpa, target_roas, portfolio_strategy",
        "metrics": "impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa, search_impr_share, search_lost_is_budget, search_lost_is_rank",
    },
    "adgroups": {
        "fields": "name, status, campaign, type",
        "metrics": "impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa",
    },
    "keywords": {
        "fields": "keyword, match_type, quality_score, status, campaign, adgroup",
        "metrics": "impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc, cpa",
    },
    "search_terms": {
        "fields": "term, campaign, adgroup, status",
        "metrics": "impressions, clicks, cost, conversions, conv_value",
    },
    "ads": {
        "fields": "ad_id, ad_type, status, strength, campaign, adgroup",
        "metrics": "impressions, clicks, cost, conversions, ctr",
    },
    "pmax_search_terms": {
        "fields": "term, campaign, campaign_type",
        "metrics": "impressions, clicks, cost, conversions, conv_value",
    },
    "geo_performance": {
        "fields": "campaign, campaign_type, campaign_status, country_id, location_type",
        "metrics": "impressions, clicks, cost, conversions, conv_value, ctr, avg_cpc",
    },
    "user_locations": {
        "fields": "campaign, campaign_type, campaign_status, country_id, targeting_location",
        "metrics": "impressions, clicks, cost, conversions, conv_value",
    },
    "location_targeting": {
        "fields": "campaign, campaign_type, geo_target, bid_modifier, negative",
        "metrics": None,
    },
    "proximity": {
        "fields": "campaign, campaign_type, city, postal_code, radius, radius_units, negative",
        "metrics": None,
    },
    "geo_settings": {
        "fields": "name, status, type, positive_geo_type, negative_geo_type",
        "metrics": None,
    },
    "change_history": {
        "fields": "campaign, change_time, resource_type, operation, resource_name, changed_resource, changed_fields, new_resource, old_resource, user_email, client_type",
        "metrics": None,
    },
}

# Mapowanie FROM <resource> w surowym GAQL → engine entity lub info o polach
GAQL_RESOURCES = {
    # Zasoby obsługiwane przez engine.execute() — ZAWSZE sugeruj engine
    "campaign": {"engine": "campaigns"},
    "ad_group": {"engine": "adgroups"},
    "keyword_view": {"engine": "keywords"},
    "search_term_view": {"engine": "search_terms"},
    "ad_group_ad": {"engine": "ads"},
    "geographic_view": {"engine": "geo_performance"},
    "user_location_view": {"engine": "user_locations"},
    "change_event": {"engine": "change_history"},
    "campaign_search_term_insight": {"engine": "pmax_search_terms"},
    # Zasoby BEZ metryk — ostrzeż o braku metrics.*
    "campaign_criterion": {
        "no_metrics": True,
        "fields": "campaign.name, campaign_criterion.criterion_id, campaign_criterion.type, "
        "campaign_criterion.location.geo_target_constant, campaign_criterion.negative, "
        "campaign_criterion.bid_modifier",
    },
    "bidding_strategy": {
        "no_metrics": True,
        "fields": "bidding_strategy.resource_name, bidding_strategy.name, bidding_strategy.type, "
        "bidding_strategy.target_roas.target_roas, bidding_strategy.target_cpa.target_cpa_micros",
    },
    "campaign_budget": {
        "no_metrics": True,
        "fields": "campaign_budget.resource_name, campaign_budget.amount_micros, "
        "campaign_budget.name, campaign_budget.explicitly_shared",
    },
    "label": {
        "no_metrics": True,
        "fields": "label.resource_name, label.id, label.name",
    },
    "customer": {
        "no_metrics": True,
        "fields": "customer.id, customer.descriptive_name, customer.currency_code, "
        "customer.time_zone",
    },
    # Zasoby Z metrykami ale bez engine entity
    "campaign_audience_view": {
        "has_metrics": True,
        "fields": "campaign.name, campaign_criterion.criterion_id",
    },
    "shopping_performance_view": {
        "has_metrics": True,
        "fields": "segments.product_title, segments.product_item_id, segments.product_type_l1, "
        "metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, "
        "metrics.conversions_value",
    },
}


def extract_entities(command: str) -> list[str]:
    """Wyciągnij nazwy entity z komendy bash."""
    matches = re.findall(r"""entity\s*=\s*['"](\w+)['"]""", command)
    return [m for m in matches if m in SCHEMA]


def extract_gaql_resources(command: str) -> list[str]:
    """Wyciągnij FROM <resource> z surowego GAQL w komendzie."""
    return re.findall(r"FROM\s+(\w+)", command, re.IGNORECASE)


def inject_context() -> None:
    """PreToolUse hook — wstrzykuj SCHEMA kontekst przy API calls."""
    try:
        data = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, ValueError):
        return

    command = data.get("tool_input", {}).get("command", "")

    has_api = any(p in command for p in API_PATTERNS)
    if not has_api:
        return

    lines = []

    # Wykryj entity → wstrzyknij SCHEMA
    entities = extract_entities(command)
    for ent in entities:
        schema = SCHEMA[ent]
        lines.append(f"SCHEMA {ent} → klucze w result.data:")
        lines.append(f"  fields: {schema['fields']}")
        if schema["metrics"]:
            lines.append(f"  metrics: {schema['metrics']}")
            lines.append(f"  derived (auto): roas, conv_rate, cpc")
        else:
            lines.append(f"  (brak metryk — encja bez dat)")

    # client.query() → GAQL-specific context
    if "client.query" in command:
        lines.append(
            "GAQL syntax: w zapytaniu pisz metrics.cost_micros, campaign.name, "
            "campaign_budget.amount_micros"
        )
        lines.append(
            "  Wyniki client.query() → KRÓTKIE KLUCZE (auto-konwersja):"
        )
        lines.append(
            "    cost_micros→cost | campaign.name→name | amount_micros→budget | "
            "bidding_strategy_type→bidding_strategy_type"
        )
        lines.append(
            "    NIE ISTNIEJĄ w wynikach: cost_micros, campaign_name, amount_micros"
        )
        lines.append(
            "  pole w WHERE MUSI być w SELECT | brak OR i != | "
            "average_cpc nadal w micros"
        )

        # Parsuj FROM <resource> → wstrzyknij kontekst zasobu
        resources = extract_gaql_resources(command)
        for res in resources:
            info = GAQL_RESOURCES.get(res)
            if not info:
                continue

            if "engine" in info:
                ent = info["engine"]
                schema = SCHEMA.get(ent, {})
                lines.append(
                    f"  ⚠ '{res}' → UŻYJ engine.execute(entity='{ent}') "
                    f"zamiast client.query() (auto klucze, cache, agregacja)"
                )
                if schema:
                    lines.append(f"    result.data klucze: {schema['fields']}")
                    if schema.get("metrics"):
                        lines.append(f"    metryki: {schema['metrics']}")
                    else:
                        lines.append(f"    BEZ METRYK")
            elif info.get("no_metrics"):
                lines.append(
                    f"  ⚠ '{res}' BEZ METRYK — NIE używaj metrics.*, "
                    f"NIE filtruj po cost/clicks/impressions"
                )
                lines.append(f"    Dostępne pola: {info['fields']}")
            elif info.get("has_metrics"):
                lines.append(f"  '{res}' — pola: {info['fields']}")

    # client.mutate() → odesłanie do knowledge-scripts.md
    if "client.mutate" in command:
        lines.append(
            "MUTACJE → przeczytaj knowledge-scripts.md § 7 przed mutacją. "
            "Dry-run domyślnie."
        )

    # Registry / Account
    if "Registry(" in command or "ctx.reg" in command or "ctx.account" in command or ".account." in command:
        lines.append(
            "Account → atrybuty: id, name, alias, currency, configured, rules, "
            "skip_labels, safety, mcc_id (NIE customer_id!)"
        )

    # connect() → BdosContext + Account
    if "connect(" in command:
        lines.append(
            "BdosContext → ctx.client, ctx.engine, ctx.store, ctx.reg (NIE .registry!), ctx.account"
        )
        lines.append(
            "Account (ctx.account) → id, name, alias, currency, configured, rules, "
            "skip_labels, safety, mcc_id (NIE customer_id!)"
        )

    # RuleEngine / findings
    if "RuleEngine(" in command or ".findings" in command:
        lines.append(
            "DiagnosticReport → .findings, .high, .medium, .low, .period (NIE .days!), .summary"
        )
        lines.append(
            "Finding → .rule_name, .severity, .entity_type, .entity_name, .message, "
            ".raw_data (NIE .data!)"
        )

    # Ogólne przypomnienie gdy API ale brak bardziej specyficznego kontekstu
    if (
        not entities
        and "client.query" not in command
        and "client.mutate" not in command
        and "Registry(" not in command
        and "ctx.reg" not in command
        and "connect(" not in command
        and "RuleEngine(" not in command
        and ".findings" not in command
    ):
        lines.append(
            "API → iteruj result.data (NIE result) | "
            "ctx.reg (NIE .registry) | .raw_data (NIE .data na Finding)"
        )

    if lines:
        print("\n".join(lines))


def clear_flag() -> None:
    """Legacy — czyści starą flagę jeśli istnieje."""
    old_flag = Path.home() / ".bdos" / ".knowledge_read_flag"
    if old_flag.exists():
        old_flag.unlink()


if __name__ == "__main__":
    import platform

    if platform.system() == "Windows":
        sys.stdout.reconfigure(encoding="utf-8")

    action = sys.argv[1] if len(sys.argv) > 1 else ""

    if action == "bash_check":
        inject_context()
    elif action == "read_check":
        pass  # legacy — no-op
    elif action == "clear":
        clear_flag()
    else:
        print("Usage: knowledge_gate.py [bash_check|read_check|clear]")
        sys.exit(1)
